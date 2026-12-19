"""Phone codes: the 6 digits of an authenticator app (TOTP, RFC 6238), and the recovery codes that replace them once each.

Nothing here talks to the network. The app and IT Factory share a secret; both compute the code from it and the time.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

STEP, DIGITS = 30, 6
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i: easy to read back from paper


def new_secret() -> str:
    """160 random bits, written in base32 as the apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def _key(secret: str) -> bytes:
    secret = secret.replace(" ", "").upper()
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


def code_at(secret: str, step: int) -> str:
    mac = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    at = mac[-1] & 15
    return str((struct.unpack(">I", mac[at:at + 4])[0] & 0x7FFFFFFF) % 10 ** DIGITS).zfill(DIGITS)


def step_now(at: float | None = None) -> int:
    return int((time.time() if at is None else at) // STEP)


def check(secret: str, code: str, last_step: int = 0, at: float | None = None) -> int | None:
    """The time step of a right code, or None. One step before or after is accepted (a clock 30 seconds off).

    A step already used, or older, is refused: a code that someone saw cannot be used again.
    """
    code = "".join(c for c in code if c.isdigit())
    if len(code) != DIGITS:
        return None
    now = step_now(at)
    for step in (now - 1, now, now + 1):
        if step > last_step and hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


FAR = 20  # steps of 30 seconds: 10 minutes each way


def apart(secret: str, code: str, at: float | None = None) -> int | None:
    """2.5g: a wrong code that is the right one 1 to 10 minutes away: how many seconds the phone is ahead (or behind, below 0).

    Only to say it (Jerem, 19 December 09:56: "I have to enter the code several time before it accepts"): such a code is still refused.
    """
    code = "".join(c for c in code if c.isdigit())
    if len(code) != DIGITS:
        return None
    now = step_now(at)
    for d in sorted(range(-FAR, FAR + 1), key=abs):
        if abs(d) > 1 and hmac.compare_digest(code_at(secret, now + d), code):
            return d * STEP
    return None


def apart_words(secs: int) -> str:
    """The words of a refused code that is right at another time."""
    n = abs(secs)
    much = f"about {round(n / 60)} minutes" if n >= 120 else f"about {n} seconds"
    return (f"Wrong code for this time. Your phone is {much} {'ahead of' if secs > 0 else 'behind'} the server of IT Factory: "
            "set the time of your phone to automatic, or ask an admin to check the time of the server (scripts/check.sh).")


def uri(secret: str, account: str, issuer: str) -> str:
    """What the QR code holds.

    Microsoft Authenticator ("Other account"), Okta Verify ("Other"), Google Authenticator, FreeOTP, Aegis, KeePassXC and Bitwarden all read it.
    """
    label = quote(f"{issuer}:{account}", safe=":@")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits={DIGITS}&period={STEP}"


def recovery_codes(n: int = 10) -> list[str]:
    one = lambda: "".join(secrets.choice(ALPHABET) for _ in range(4))  # noqa: E731
    return [f"{one()}-{one()}" for _ in range(n)]


def clean(code: str) -> str:
    """A recovery code as typed: any case, with or without the dash."""
    return "".join(c for c in code.lower() if c in ALPHABET)
