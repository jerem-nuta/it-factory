"""Column types that keep people and documents encrypted in the database. The application sees plain values.

Name: a user name (login@directory, a service account, the person who did something). Always the same encrypted
text for the same name, so equality, IN and unique still work in SQL; sorting and LIKE do not.
Names: a JSON list of such names.
Sealed: any other text, encrypted with AES-256-GCM and tied to its table and column.
Files are encrypted by the routes themselves, tied to their own record: see crypto.Box.seal_bytes.
"""

from sqlalchemy import LargeBinary, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import TypeDecorator

from . import crypto


class Name(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else crypto.box().name(value)

    def process_result_value(self, value, dialect):
        return None if value is None else crypto.box().unname(value)


class Names(TypeDecorator):
    impl = JSONB
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else [crypto.box().name(x) for x in value]

    def process_result_value(self, value, dialect):
        return None if value is None else [crypto.box().unname(x) for x in value]


class Sealed(TypeDecorator):
    impl = LargeBinary
    cache_ok = True

    def __init__(self, place: str):
        super().__init__()
        self.place = place

    def process_bind_param(self, value, dialect):
        return None if value is None else crypto.box().seal(value, self.place)

    def process_result_value(self, value, dialect):
        return None if value is None else crypto.box().unseal(value, self.place)


ENCRYPTED = (Name, Names, Sealed)


def raw_type(t):
    """The type in the database, without encryption: for copies, backups and key changes."""
    return t.impl_instance if isinstance(t, ENCRYPTED) else t
