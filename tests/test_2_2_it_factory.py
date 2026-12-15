"""2.2: Adminbox is now IT Factory. What Adminbox made still opens, and its database shows the new name."""

import base64
import os

import pytest

from itfactory import crypto


def key():
    return base64.b64decode(crypto.new_key())


def test_new_backup_files_are_marked_it_factory():
    data = crypto.lock(b"content", "a long password")
    assert data.startswith(b"ITFACTORY-BACKUP-1\n") and crypto.unlock(data, "a long password") == b"content"


def test_a_backup_file_made_by_adminbox_opens(monkeypatch):
    """The same format with the old first line, as Adminbox 2.1 wrote it (lock() of 2.1, line for line)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    old = b"ADMINBOX-BACKUP-1\n"
    salt, nonce = os.urandom(16), os.urandom(12)
    data = old + salt + nonce + AESGCM(crypto._backup_key("a long password", salt)).encrypt(nonce, b"from adminbox", old)
    assert crypto.unlock(data, "a long password") == b"from adminbox"
    with pytest.raises(crypto.WrongPassword):
        crypto.unlock(data, "another password")
    with pytest.raises(ValueError, match="not an IT Factory backup"):
        crypto.unlock(b"SOMETHING-ELSE\n" + data[len(old):], "a long password")


def test_what_adminbox_sealed_still_opens():
    """The label that derives the keys is still the word adminbox: a new word would leave every sealed value unreadable."""
    k = key()
    sealed_by_adminbox = crypto.Box(k, b"adminbox").seal("svc-backup password", "account:7")
    assert crypto.Box(k).unseal(sealed_by_adminbox, "account:7") == "svc-backup password"
    assert crypto.Box(k).key_id == crypto.Box(k, b"adminbox").key_id != crypto.Box(k, b"itfactory").key_id


def test_an_adminbox_database_shows_the_new_name(admin):
    """Migration 0015: the name Adminbox becomes IT Factory; a name an admin chose is kept."""
    from alembic import command

    from itfactory import core, db
    engine = db.db.engine
    for stored, shown in [("Adminbox", "IT Factory"), ("Lab tools", "Lab tools")]:
        with db.session() as s:
            core.put_setting(s, "general", {**core.general(s), "name": stored})
            s.commit()
        with engine.begin() as c:
            command.downgrade(db._alembic(c), "0014")
        assert db.revision(engine) == "0014"
        db.migrate(engine)
        assert db.revision(engine) == db.newest_revision()
        assert admin.get("/api/public").json()["app"] == shown


def test_requests_carry_the_it_factory_header(admin, user):
    """The check against requests sent from other sites reads X-It-Factory now."""
    body = {"kind": "password", "name": "x", "value": "y"}
    assert user.post("/api/secrets", json=body, headers={"X-It-Factory": ""}).status_code == 403
    assert user.post("/api/secrets", json=body, headers={"X-Adminbox": "1", "X-It-Factory": ""}).status_code == 403
