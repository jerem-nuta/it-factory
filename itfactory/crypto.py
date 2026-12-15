"""Encryption of everything secret: AES-256-GCM with one master key kept outside the database.

Each value is tied to the place it is stored in (the "place" argument). A value copied
from one record to another cannot be opened, so the database alone cannot be used to
swap one password for another.

Stored format: version (1 byte), key id (4 bytes), nonce (12 bytes), encrypted text.
"""

import base64
import binascii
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

    def __init__(self, key: bytes, label: bytes = b"adminbox"):
        # label: kept from Adminbox, the name before 2.2: it derives every key, so another word would leave all
        # that is sealed unreadable. b"strongbox" opens what versions 1.0c and older wrote, under their first name.
        self._aes = AESGCM(key)
        self.key_id = hashlib.sha256(label + b" key id" + key).digest()[:4]
        self._mac = hashlib.sha256(label + b" tokens" + key).digest()
        self._siv = AESSIV(hashlib.sha512(label + b" names" + key).digest())
        self._words = hashlib.sha256(label + b" search words" + key).digest()

    def seal(self, text: str, place: str) -> bytes:
        nonce = os.urandom(12)
        return VERSION + self.key_id + nonce + self._aes.encrypt(nonce, text.encode(), place.encode())

    def unseal(self, blob: bytes, place: str) -> str:
        blob = bytes(blob)
        if blob[:1] != VERSION or blob[1:5] != self.key_id:
            raise KeyProblem("This secret was encrypted with another master key.")
        try:
            return self._aes.decrypt(blob[5:17], blob[17:], place.encode()).decode()
        except InvalidTag:
            raise KeyProblem("This secret cannot be opened: it was changed or moved in the database.") from None

    def seal_bytes(self, data: bytes, place: str) -> bytes:
        nonce = os.urandom(12)
        return VERSION + self.key_id + nonce + self._aes.encrypt(nonce, bytes(data), place.encode())

    def unseal_bytes(self, blob: bytes, place: str) -> bytes:
        blob = bytes(blob)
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
        _box = Box(load_key())
    return _box


def use_key(key: bytes) -> None:
    global _box
    _box = Box(key)


# ---------- files protected by a password (backups)

BACKUP_MAGIC = b"ITFACTORY-BACKUP-1\n"
OLD_MAGICS = (b"ADMINBOX-BACKUP-1\n",)  # files made by Adminbox, 2.1 and older, open too


class WrongPassword(Exception):
    pass


def _backup_key(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode())


def lock(data: bytes, password: str) -> bytes:
    salt, nonce = os.urandom(16), os.urandom(12)
    return BACKUP_MAGIC + salt + nonce + AESGCM(_backup_key(password, salt)).encrypt(nonce, data, BACKUP_MAGIC)


def unlock(data: bytes, password: str) -> bytes:
    magic = next((m for m in (BACKUP_MAGIC, *OLD_MAGICS) if data.startswith(m)), None)
    if magic is None:
        raise ValueError("This is not an IT Factory backup file.")
    rest = data[len(magic):]
    salt, nonce, body = rest[:16], rest[16:28], rest[28:]
    try:
        return AESGCM(_backup_key(password, salt)).decrypt(nonce, body, magic)
    except InvalidTag:
        raise WrongPassword("Wrong backup password, or the file is damaged.") from None
