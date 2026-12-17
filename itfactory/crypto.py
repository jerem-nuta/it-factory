"""Encryption of everything secret: AES-256-GCM with one master key kept outside the database.

Each value is tied to the place it is stored in (the "place" argument). A value copied
from one record to another cannot be opened, so the database alone cannot be used to
swap one password for another.

Stored format: version (1 byte), key id (4 bytes), nonce (12 bytes), encrypted text.

2.4b, two keys (the protection of the read-only server's passwords, agreed 17 December): the master key (names, Activity,
settings, directory, phone codes) and the vault key (account passwords, SSH private keys, My secrets, passwords waiting in a
rotation or a reset, booking passwords). The first byte says which key sealed a value: 1 the master key, 2 the vault key; a
value sealed before 2.4b opens as before. The vault key is used for new values once Maintenance, Keys has given the vault its
own key (VAULT_ON). On a read-only server no key is on disk: the master key is in memory, the vault key in the keeper, which
opens one value at a time for a named person (WHO).
"""

import base64
import binascii
import contextvars
import hashlib
import hmac
import os
import re
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, AESSIV
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from . import config

VERSION = b"\x01"
VAULT = b"\x02"  # 2.4b: sealed with the vault key
# 2.4b: the places whose values the vault key seals, once the vault has its own key
VAULT_PLACES = ("account password:", "account key:", "personal secret:", "account.pending", "demand.handout", "booking pending:")
WHO: contextvars.ContextVar[str] = contextvars.ContextVar("who opens a vault value", default="")
VAULT_ON = False  # set from the setting "vault" at start, and by Maintenance, Keys (keys.py)


def is_vault(place: str) -> bool:
    """A place whose values the vault key seals."""
    return place.startswith(VAULT_PLACES)


class KeyProblem(Exception):
    """The master key is missing, unreadable or does not match."""


def new_key() -> str:
    return base64.b64encode(secrets.token_bytes(32)).decode()


def parse_key(text: str) -> bytes:
    try:
        raw = base64.b64decode(text.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise KeyProblem("The master key is not valid. It must be 32 random bytes written in base64.") from None
    if len(raw) != 32:
        raise KeyProblem("The master key is not valid. It must be exactly 32 bytes long.")
    return raw


class Box:
    """Encrypts and decrypts with one master key."""

    def __init__(self, key: bytes, label: bytes = b"it-factory", vault: bytes | None = None, keeper=None):
        # label: it derives every key; another word would leave all that is sealed unreadable.
        # vault: the vault key (2.4b), on a full server; keeper: on a read-only server, what opens vault values instead.
        self._aes = AESGCM(key)
        self._vault = AESGCM(vault) if vault else None
        self.vault_id = vault_id(vault) if vault else b""
        self.keeper = keeper
        self.key_id = hashlib.sha256(label + b" key id" + key).digest()[:4]
        self._mac = hashlib.sha256(label + b" tokens" + key).digest()
        self._siv = AESSIV(hashlib.sha512(label + b" names" + key).digest())
        self._words = hashlib.sha256(label + b" search words" + key).digest()

    def seal(self, text: str, place: str) -> bytes:
        return self.seal_bytes(text.encode(), place)

    def unseal(self, blob: bytes, place: str) -> str:
        blob = bytes(blob)
        if blob[:1] == VAULT:
            return self._vault_open(blob, place).decode()
        if blob[:1] != VERSION or blob[1:5] != self.key_id:
            raise KeyProblem("This secret was encrypted with another master key.")
        try:
            return self._aes.decrypt(blob[5:17], blob[17:], place.encode()).decode()
        except InvalidTag:
            raise KeyProblem("This secret cannot be opened: it was changed or moved in the database.") from None

    def seal_bytes(self, data: bytes, place: str) -> bytes:
        nonce = os.urandom(12)
        if VAULT_ON and is_vault(place):
            if self._vault is None:
                raise KeyProblem("The vault has its own key, and this server does not have it: no password can be kept here.")
            return VAULT + self.vault_id + nonce + self._vault.encrypt(nonce, bytes(data), place.encode())
        return VERSION + self.key_id + nonce + self._aes.encrypt(nonce, bytes(data), place.encode())

    def seal_master(self, data: bytes, place: str) -> bytes:
        """Seal with the master key whatever the place: a key change back, and the tests."""
        nonce = os.urandom(12)
        return VERSION + self.key_id + nonce + self._aes.encrypt(nonce, bytes(data), place.encode())

    def seal_vault(self, data: bytes, place: str) -> bytes:
        """Seal with the vault key whatever VAULT_ON says: Give the vault its own key (keys.py)."""
        if self._vault is None:
            raise KeyProblem("This server has no vault key.")
        nonce = os.urandom(12)
        return VAULT + self.vault_id + nonce + self._vault.encrypt(nonce, bytes(data), place.encode())

    def _vault_open(self, blob: bytes, place: str) -> bytes:
        if self.keeper is not None:  # a read-only server: the keeper opens it, for a named person, within its limits
            return self.keeper.open(blob, place, WHO.get())
        if self._vault is None or blob[1:5] != self.vault_id:
            raise KeyProblem("This secret was sealed with the vault key, which this server does not have.")
        try:
            return self._vault.decrypt(blob[5:17], blob[17:], place.encode())
        except InvalidTag:
            raise KeyProblem("This secret cannot be opened: it was changed or moved in the database.") from None

    def unseal_bytes(self, blob: bytes, place: str) -> bytes:
        blob = bytes(blob)
        if blob[:1] == VAULT:
            return self._vault_open(blob, place)
        if blob[:1] != VERSION or blob[1:5] != self.key_id:
            raise KeyProblem("This document was encrypted with another master key.")
        try:
            return self._aes.decrypt(blob[5:17], blob[17:], place.encode())
        except InvalidTag:
            raise KeyProblem("This document cannot be opened: it was changed or moved in the database.") from None

    # User names: always the same encrypted text for the same name, so that the database can still find
    # "the addresses of this person" without ever holding the name. AES-SIV is made for exactly this.
    def name(self, text: str) -> str:
        if not text:
            return ""
        return "n1." + base64.urlsafe_b64encode(self._siv.encrypt(text.encode(), [b"user name"])).decode().rstrip("=")

    def unname(self, token: str) -> str:
        if not token:
            return ""
        if not token.startswith("n1."):
            raise KeyProblem("A user name in the database is not encrypted.")
        raw = token[3:]
        try:
            return self._siv.decrypt(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), [b"user name"]).decode()
        except (InvalidTag, binascii.Error, ValueError):
            raise KeyProblem("A user name cannot be opened: it was encrypted with another master key, or changed.") from None

    # Activity search: each word of a record is kept only as a keyed fingerprint, found through an index.
    def fingerprint(self, word: str) -> str:
        return hmac.new(self._words, word.lower().encode(), hashlib.sha256).hexdigest()[:24]

    def words(self, *texts: str) -> list[str]:
        return sorted({self.fingerprint(w) for x in texts for w in search_words(x)})

    def token_hash(self, token: str) -> str:
        """Session tokens are stored only as this hash."""
        return hmac.new(self._mac, token.encode(), hashlib.sha256).hexdigest()


WORD = re.compile(r"[\w.@:/-]+")


def search_words(text: str) -> set[str]:
    """alice.martin@lab.test gives alice.martin@lab.test, alice.martin, lab.test, alice, martin, lab, test."""
    out = set()
    for w in WORD.findall((text or "").lower()):
        w = w.strip(".:/-")
        if not w:
            continue
        out.add(w)
        out.update(x for x in re.split(r"@", w) if x)
        out.update(x for x in re.split(r"[.@:/-]", w) if x)
    return {w[:120] for w in out}


_box: Box | None = None


def vault_id(key: bytes, label: bytes = b"it-factory") -> bytes:
    """The 4 bytes that name a vault key in what it seals, and on the pages (as hex)."""
    return hashlib.sha256(label + b" vault key id" + key).digest()[:4]


def load_vault(path: str | None = None) -> bytes | None:
    """The vault key of a full server, when it has one (2.4b): /etc/it-factory/vault/vault.key on the host."""
    path = path or config.VAULT_KEY_FILE
    try:
        with open(path, encoding="ascii") as f:
            return parse_key(f.read())
    except (FileNotFoundError, NotADirectoryError):
        return None
    except PermissionError:
        raise KeyProblem(f"The vault key file {path} exists but IT Factory may not read it.") from None
    except (UnicodeDecodeError, IsADirectoryError):
        raise KeyProblem(f"{path} is not a vault key file.") from None


def load_key(path: str | None = None) -> bytes:
    path = path or config.KEY_FILE
    try:
        with open(path, encoding="ascii") as f:
            return parse_key(f.read())
    except FileNotFoundError:
        raise KeyProblem(f"The master key file {path} does not exist.") from None
    except PermissionError:
        raise KeyProblem(f"The master key file {path} exists but IT Factory may not read it.") from None
    except (UnicodeDecodeError, IsADirectoryError):
        raise KeyProblem(f"{path} is not a master key file.") from None


def box() -> Box:
    global _box
    if _box is None:
        if config.READONLY:  # 2.4b: no key on the disk of a read-only server; it opens from the primary or with key shares
            raise KeyProblem("This read-only server is locked: its keys come from the primary, or from two key shares.")
        _box = Box(load_key(), vault=load_vault())
    return _box


def use_key(key: bytes, vault: bytes | None = None, keeper=None) -> None:
    global _box
    _box = Box(key, vault=vault, keeper=keeper)


def forget() -> None:
    """A read-only server closes: its keys leave its memory."""
    global _box
    _box = None


def is_open() -> bool:
    """The keys are in memory (on a full server, they load from the disk at the first use)."""
    return _box is not None


# ---------- files protected by a password (backups)

BACKUP_MAGIC = b"ITFACTORY-BACKUP-1\n"


class WrongPassword(Exception):
    pass


def _backup_key(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode())


def lock(data: bytes, password: str) -> bytes:
    salt, nonce = os.urandom(16), os.urandom(12)
    return BACKUP_MAGIC + salt + nonce + AESGCM(_backup_key(password, salt)).encrypt(nonce, data, BACKUP_MAGIC)


def unlock(data: bytes, password: str) -> bytes:
    magic = BACKUP_MAGIC
    if not data.startswith(magic):
        raise ValueError("This is not an IT Factory backup file.")
    rest = data[len(magic):]
    salt, nonce, body = rest[:16], rest[16:28], rest[28:]
    try:
        return AESGCM(_backup_key(password, salt)).decrypt(nonce, body, magic)
    except InvalidTag:
        raise WrongPassword("Wrong backup password, or the file is damaged.") from None
