"""2.4b: the keys of IT Factory, as the protection of the read-only server's passwords was agreed on 17 December.

The vault's own key (all or nothing), the key shares (2 of 3), the one-time handshake with a read-only server, its signed asks,
the approval on the primary with a fresh phone code, the alarms, and the keeper's limits.
"""

import base64
import datetime as dt
import json

import pytest
from conftest import FOLDER, audit, sql
from test_2_3c_breakglass import jeremie  # noqa: F401  the fixture: a maintenance admin with a phone code

from itfactory import config, crypto, dbmove, keeper, keys, readonly
from itfactory.core import Stop, put_setting
from itfactory.db import session
from itfactory.tables import ReadonlyServer, now


@pytest.fixture
def vault_key(monkeypatch):
    """This server has a vault key beside its master key (scripts/vault-key.sh)."""
    path = FOLDER / "vault.key"
    path.write_text(crypto.new_key())
    monkeypatch.setattr(config, "VAULT_KEY_FILE", str(path))
    crypto.forget()
    yield crypto.load_vault(str(path))
    crypto.forget()
    crypto.VAULT_ON = False


def accounts(admin, user):
    a = admin.post("/api/accounts", json={"name": "svc-backup", "desc": "", "passwords": {"": "Backup-Pass-1!"}}).json()["id"]
    assert user.post("/api/secrets", json={"name": "my token", "kind": "password", "value": "tok-123456"}).status_code == 200
    return a


def first_bytes(table: str, col: str) -> set:
    return {bytes(r[0])[:1] for r in sql(f"SELECT {col} FROM {table} WHERE {col} IS NOT NULL")}  # noqa: S608  test tables


def test_the_vault_gets_its_own_key_all_at_once(admin, user, jeremie, vault_key):  # noqa: F811
    a = accounts(admin, user)
    v = jeremie.get("/api/keys").json()
    assert v["vault"]["on"] is False and v["vault"]["here"] and v["vault"]["left"] == 2
    r = jeremie.post("/api/keys/vault", json={"code": jeremie.code()})
    assert r.status_code == 409 and "backup" in r.json()["error"]
    r = jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True})
    assert r.status_code == 200, r.text
    assert r.json()["vault"]["on"] and r.json()["vault"]["left"] == 0
    assert first_bytes("account_password", "secret") == {b"\x02"} and first_bytes("personal_secret", "secret") == {b"\x02"}
    # the same values open as before, and a new one is sealed with the vault key at once
    assert admin.post(f"/api/accounts/{a}/reveal", json={"env": ""}).json()["value"] == "Backup-Pass-1!"
    s = user.state()["secrets"][0]["id"]
    assert user.post(f"/api/secrets/{s}/reveal", json={}).json()["value"] == "tok-123456"
    admin.post("/api/accounts", json={"name": "svc-new", "desc": "", "passwords": {"": "New-Pass-2!"}})
    assert first_bytes("account_password", "secret") == {b"\x02"}
    assert jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True}).status_code == 409  # given already
    assert any("Vault given its own key" in x for x in audit())


def test_without_a_vault_key_on_the_server_nothing_moves(admin, user, jeremie, monkeypatch):  # noqa: F811
    accounts(admin, user)
    monkeypatch.setattr(config, "VAULT_KEY_FILE", str(FOLDER / "nothing-here" / "vault.key"))
    crypto.forget()
    r = jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True})
    assert r.status_code == 409 and "vault-key.sh" in r.json()["error"]
    assert first_bytes("account_password", "secret") == {b"\x01"}
    crypto.forget()


def test_all_or_nothing(admin, user, jeremie, vault_key, monkeypatch):  # noqa: F811
    accounts(admin, user)
    admin.post("/api/accounts", json={"name": "svc-two", "desc": "", "passwords": {"": "Two-Pass-2!"}})
    calls = []
    real = crypto.Box.seal_vault

    def breaks(self, data, place):
        calls.append(place)
        if len(calls) == 2:
            raise OSError("the disk is full")
        return real(self, data, place)
    monkeypatch.setattr(crypto.Box, "seal_vault", breaks)
    assert jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True}).status_code == 500
    assert first_bytes("account_password", "secret") == {b"\x01"} and len(calls) == 2
    monkeypatch.setattr(crypto.Box, "seal_vault", real)
    crypto.VAULT_ON = False
    assert jeremie.get("/api/keys").json()["vault"]["on"] is False


def test_every_server_must_have_the_same_vault_key(admin, user, jeremie, vault_key):  # noqa: F811
    accounts(admin, user)
    with session() as s:
        put_setting(s, "copies", {"itf-2": {"v": "2.4b", "seen": now().isoformat(timespec="seconds"), "vault": "deadbeef"}})
        s.commit()
    r = jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True})
    assert r.status_code == 409 and "itf-2" in r.json()["error"]
    with session() as s:
        put_setting(s, "copies", {"itf-2": {"v": "2.4a", "seen": now().isoformat(timespec="seconds"), "vault": crypto.box().vault_id.hex()}})
        s.commit()
    r = jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True})
    assert r.status_code == 409 and "2.4b" in r.json()["error"]


def test_a_master_key_change_keeps_the_vault_values():
    m1, m2, v = crypto.parse_key(crypto.new_key()), crypto.parse_key(crypto.new_key()), crypto.parse_key(crypto.new_key())
    old, new = crypto.Box(m1, vault=v), crypto.Box(m2, vault=v)
    in_vault = old.seal_vault(b"secret", "account password:x:")
    in_master = old.seal_master(b"name", "setting:x")
    assert dbmove._re(old, new, in_vault, "account password:x:") == in_vault
    again = dbmove._re(old, new, in_master, "setting:x")
    assert again[:1] == crypto.VERSION and new.unseal_bytes(again, "setting:x") == b"name"


def test_key_shares(admin, user, jeremie, vault_key):  # noqa: F811
    accounts(admin, user)
    r = jeremie.post("/api/keys/shares", json={"code": jeremie.code(), "holders": ["jeremie@local", "a.martin", "A.Martin"]})
    assert r.status_code == 400 and "different" in r.json()["error"]
    r = jeremie.post("/api/keys/shares", json={"code": jeremie.code(), "holders": ["jeremie@local", "a.martin", "s.dubois"]})
    assert r.status_code == 200, r.text
    shares = [x["text"] for x in r.json()["given"]]
    assert [x["holder"] for x in r.json()["given"]] == ["jeremie@local", "a.martin", "s.dubois"]
    assert [x["holder"] for x in jeremie.get("/api/keys").json()["shares"]["holders"]] == ["jeremie@local", "a.martin", "s.dubois"]
    assert all(t.startswith(f"ITF{i + 1}-") and len(t.split("-")) == 16 for i, t in enumerate(shares))
    assert not any(t.split("-", 1)[1].replace("-", "") in str(sql("SELECT value::text FROM setting")) for t in shares)  # only fingerprints kept
    master, vkey = crypto.load_key(), vault_key
    with session() as s:
        for pair in ([shares[0], shares[1]], [shares[2], shares[0]]):
            assert keys.open_with_shares(s, pair) == (master, vkey)
        with pytest.raises(Stop, match="two shares"):
            keys.open_with_shares(s, [shares[1]])
        bad = shares[1][:-1] + ("A" if shares[1][-1] != "A" else "B")
        with pytest.raises(Stop, match="Share 2 has a mistake"):
            keys.check_share(s, bad)
        with pytest.raises(Stop, match="same share"):
            keys.open_with_shares(s, [shares[0], shares[0]])
    # new shares make the old ones useless
    other = jeremie.post("/api/keys/shares", json={"code": jeremie.code(), "holders": ["x", "y", "z"]}).json()["given"]
    with session() as s:
        with pytest.raises(Stop, match="not one of the shares"):
            keys.check_share(s, shares[0])
        assert keys.check_share(s, other[2]["text"]) == 3
    assert any("Key shares made" in x for x in audit())


def test_shares_stay_good_after_a_key_change(vault_key):
    with session() as s:
        texts = keys.make_shares(s, "jeremie", ["a", "b", "c"])
        s.commit()
    new_master = crypto.parse_key(crypto.new_key())
    crypto.use_key(new_master, vault=vault_key)
    monkey_master = keys._master_bytes
    try:
        keys._master_bytes = lambda: new_master
        with session() as s:
            assert keys.reseal_escrow(s)
            s.commit()
            assert keys.open_with_shares(s, texts[1:]) == (new_master, vault_key)
    finally:
        keys._master_bytes = monkey_master


def test_the_one_time_handshake(vault_key):
    one = keys.OneTime()
    answer = keys.seal_for(one.public())
    master, vault, until = one.open(answer)
    assert master == crypto.load_key() and vault == vault_key
    assert dt.timedelta(hours=11, minutes=59) < dt.datetime.fromisoformat(until) - now() <= dt.timedelta(hours=12)
    with pytest.raises(Stop, match="another key pair"):
        keys.OneTime().open(answer)  # a copied answer opens nothing elsewhere
    other = keys.OneTime()
    forged = {**keys.seal_for(other.public()), "fp": one.fp()}
    with pytest.raises(Stop, match="does not open"):
        one.open(forged)
    changed = dict(answer, ct=base64.b64encode(b"x" * 40).decode())
    with pytest.raises(Stop, match="does not open"):
        one.open(changed)
    m, v, u = one.open(keys.seal_for(one.public(), vault=False))
    assert m == master and v is None and u == ""
    with pytest.raises(Stop, match="fingerprint"):
        keys.seal_for({**one.public(), "fp": other.fp()})
    assert len(one.fp()) == 21 and one.fp()[9:12] == " · "


def test_signed_asks():
    me = keys.identity()
    pub = base64.b64encode(keys.pub_raw(me.public_key())).decode()
    msg = keys.signed(me, {"server": "mirror-1", "at": "x"})
    assert keys.check_signed(pub, msg) == {"server": "mirror-1", "at": "x"}
    with pytest.raises(Stop, match="not signed"):
        keys.check_signed(pub, {**msg, "body": {"server": "mirror-2", "at": "x"}})
    other = base64.b64encode(keys.pub_raw(keys.identity().public_key())).decode()
    with pytest.raises(Stop, match="not signed"):
        keys.check_signed(other, msg)


# ---------- the primary: a read-only server asks, a maintenance admin opens it

def mirror(auto=False):
    me = keys.identity()
    with session() as s:
        s.add(ReadonlyServer(name="mirror-1", address="10.70.12.20", idpub=base64.b64encode(keys.pub_raw(me.public_key())).decode(), slot="ro_mirror_1",
                             meta={"site": "DC2 · Lyon", "dns": "mirror-1.emeagso2026.local", "auto": auto}))
        s.commit()
    return me


def signed(me, **body):
    return keys.signed(me, {"server": "mirror-1", "at": now().isoformat(timespec="seconds"), **body})


def test_a_read_only_server_asks_and_a_maintenance_admin_opens_it(anyone, admin, user, jeremie, vault_key):  # noqa: F811
    accounts(admin, user)
    me = mirror()
    one = keys.OneTime()
    r = anyone.post("/api/readonly/ask", json=signed(me, pub=one.public(), why="restart", version="2.4b"))
    assert r.status_code == 200, r.text
    ask_id = r.json()["id"]
    assert anyone.post("/api/readonly/ask", json=signed(me, pub=one.public(), why="restart")).json()["id"] == ask_id  # the same pair: the same ask
    assert anyone.post("/api/readonly/ask", json=signed(keys.identity(), pub=one.public())).status_code == 403  # another key
    old = keys.signed(me, {"server": "mirror-1", "at": (now() - dt.timedelta(minutes=9)).isoformat(timespec="seconds"), "pub": one.public()})
    assert anyone.post("/api/readonly/ask", json=old).status_code == 400
    ha = jeremie.get("/api/ha").json()["readonly"]
    assert [(a["server"], a["fp"], a["address"]) for a in ha["asks"]] == [("mirror-1", one.fp(), "10.70.12.20")]
    # the vault cannot open before it has its own key; the inventory can
    r = jeremie.post(f"/api/readonly/asks/{ask_id}/open", json={"what": "both", "hours": 12, "code": jeremie.code()})
    assert r.status_code == 409 and "key of its own" in r.json()["error"]
    jeremie.post("/api/keys/vault", json={"code": jeremie.code(), "backup": True})
    assert jeremie.post(f"/api/readonly/asks/{ask_id}/open", json={"what": "both", "hours": 24, "code": jeremie.code()}).status_code == 400
    assert jeremie.post(f"/api/readonly/asks/{ask_id}/open", json={"what": "both", "hours": 12, "code": "000000"}).status_code in (400, 403)
    assert admin.post(f"/api/readonly/asks/{ask_id}/open", json={"what": "both", "hours": 12, "code": "123456"}).status_code == 403  # maintenance admins only
    r = jeremie.post(f"/api/readonly/asks/{ask_id}/open", json={"what": "both", "hours": 4, "code": jeremie.code()})
    assert r.status_code == 200, r.text
    answer = sql("SELECT answer FROM readonly_ask WHERE id = :i", i=ask_id)[0][0]
    master, vault, until = one.open(answer)
    assert master == crypto.load_key() and vault == vault_key
    assert dt.timedelta(hours=3, minutes=59) < dt.datetime.fromisoformat(until) - now() <= dt.timedelta(hours=4)
    assert jeremie.post(f"/api/readonly/asks/{ask_id}/refuse").status_code == 409  # done already
    assert not jeremie.get("/api/ha").json()["readonly"]["asks"]
    lines = audit()
    assert any("Read-only server asks for its keys mirror-1" in x for x in lines) and any("Read-only server opened mirror-1 the inventory and the vault" in x for x in lines)


def test_the_inventory_opens_by_itself_after_a_restart_when_asked(anyone, vault_key):
    me = mirror(auto=True)
    one = keys.OneTime()
    r = anyone.post("/api/readonly/ask", json=signed(me, pub=one.public(), why="restart"))
    assert r.json()["state"] == "sent"
    master, vault, until = one.open(sql("SELECT answer FROM readonly_ask")[0][0])
    assert master == crypto.load_key() and vault is None and until == ""
    two = keys.OneTime()
    assert anyone.post("/api/readonly/ask", json=signed(me, pub=two.public(), why="vault")).json()["state"] == "wait"  # never the vault


def test_the_alarms_to_the_admins(anyone, admin, user, jeremie, vault_key):  # noqa: F811
    me = mirror()
    t = now()
    locked = signed(me, open=False, vault=False, left=0, reason="", lockedSince=(t - dt.timedelta(minutes=12)).isoformat(timespec="seconds"))
    assert anyone.post("/api/readonly/status", json=locked).status_code == 200
    alarms = admin.state()["ro"]["alarms"]
    assert [a["kind"] for a in alarms] == ["locked"] and "has been locked for 12 minutes" in alarms[0]["text"] and alarms[0]["button"] == "Open it"
    assert user.state()["ro"] is None  # the admins group only
    anyone.post("/api/readonly/status", json=locked)
    assert sum("Read-only server alarm" in x for x in audit()) == 1  # once, not every minute
    soon = signed(me, open=True, vault=True, left=28 * 60, reason="", lockedSince="")
    anyone.post("/api/readonly/status", json=soon)
    a = admin.state()["ro"]["alarms"][0]
    assert a["kind"] == "soon" and "its vault closes in 28 minutes" in a["text"] and a["button"] == "Open it again"
    closed = signed(me, open=True, vault=False, left=0, reason="201 secrets in an hour (200 at most)", lockedSince="")
    anyone.post("/api/readonly/status", json=closed)
    assert admin.state()["ro"]["alarms"][0]["text"] == "mirror-1 closed its vault: 201 secrets in an hour (200 at most)."
    fine = signed(me, open=True, vault=True, left=6 * 3600, reason="", lockedSince="")
    anyone.post("/api/readonly/status", json=fine)
    assert admin.state()["ro"] is None
    from itfactory.routes import monitor
    with session() as s:
        numbers = monitor.numbers(s)
    assert 'itfactory_readonly_vault_seconds_left{server="mirror-1"} 21' in numbers and 'itfactory_readonly_locked{server="mirror-1"} 0' in numbers


def test_the_alarm_words():
    t = now()
    st = {"at": t.isoformat(), "open": True, "vault": False, "reason": "closed at 21:16"}
    assert readonly.alarm_of("mirror-1", st, t)["text"] == "mirror-1: its vault closed at 21:16."
    st = {"at": (t - dt.timedelta(minutes=5)).isoformat(), "open": True, "vault": True, "left": 7200}
    assert readonly.alarm_of("mirror-1", st, t)["kind"] == "silent"
    st = {"at": t.isoformat(), "open": True, "vault": False, "reason": "only the inventory was opened"}
    assert readonly.alarm_of("mirror-1", st, t) is None
    assert readonly.seconds_left({"at": (t - dt.timedelta(seconds=100)).isoformat(), "vault": True, "left": 1000}, t) == 900


# ---------- the keeper

def blob(vkey, value, place="account password:a:"):
    return crypto.Box(crypto.parse_key(crypto.new_key()), vault=vkey).seal_vault(value, place)


def test_the_keeper_opens_one_value_for_a_named_person_within_its_limits(monkeypatch):
    lines = []
    k = keeper.Keeper(say=lines.append)
    vkey = crypto.parse_key(crypto.new_key())
    b = blob(vkey, b"pw-1")
    assert "closed" in k.open("carol", "account password:a:", b)["error"]
    k.load(vkey, (now() + dt.timedelta(hours=12)).isoformat())
    assert base64.b64decode(k.open("carol", "account password:a:", b)["value"]) == b"pw-1"
    assert "Nobody named" in k.open("", "account password:a:", b)["error"]
    assert "changed or moved" in k.open("carol", "account password:b:", b)["error"]
    assert "not sealed with the vault key" in k.open("carol", "x", blob(crypto.parse_key(crypto.new_key()), b"x", "x"))["error"]
    monkeypatch.setattr(keeper, "PER_PERSON", 3)
    monkeypatch.setattr(keeper, "PER_SERVER", 5)
    k.opened = []
    for _ in range(3):
        assert "value" in k.open("carol", "account password:a:", b)
    assert "3 passwords opened by you" in k.open("carol", "account password:a:", b)["error"]
    assert k.status("carol")["mine"] == 3
    assert "value" in k.open("bob", "account password:a:", b) and "value" in k.open("bob", "account password:a:", b)
    r = k.open("bob", "account password:a:", b)
    assert r["closed"] and "6 secrets in an hour (5 at most)" in k.status()["reason"]
    assert "closed" in k.open("alice", "account password:a:", b)["error"]
    assert any("opened account password for carol" in x for x in lines) and any("vault closed" in x for x in lines)
    k.load(vkey, (now() - dt.timedelta(seconds=1)).isoformat())
    assert k.status()["open"] is False and k.status()["reason"].startswith("closed at")


def test_the_keeper_speaks_json_lines():
    k = keeper.Keeper(say=lambda _: None)
    vkey = crypto.parse_key(crypto.new_key())
    assert json.loads(json.dumps(k.answer(json.dumps({"op": "load", "key": base64.b64encode(vkey).decode(), "until": (now() + dt.timedelta(hours=1)).isoformat()}).encode())))["ok"]
    r = k.answer(json.dumps({"op": "open", "who": "carol", "place": "p", "blob": base64.b64encode(blob(vkey, b"v", "p")).decode()}).encode())
    assert base64.b64decode(r["value"]) == b"v"
    assert "not understand" in k.answer(b"{not json")["error"]
    assert k.answer(json.dumps({"op": "close", "why": "test"}).encode())["ok"] and k.status()["reason"] == "test"


# ---------- backups and a master key change, once the vault has its own key

def test_a_backup_names_its_vault_key(admin, user, vault_key):
    from itfactory.net import Refused
    accounts(admin, user)
    with session() as s:
        keys.give_vault_key(s, "jeremie")
        s.commit()
    data = dbmove.backup(db_engine(), "a-long-backup-password")
    assert dbmove.read_backup(data, "a-long-backup-password")["vault"] == crypto.box().vault_id.hex()
    crypto.use_key(crypto.load_key())  # a server with the same master key and no vault key
    with pytest.raises(Refused, match="vault has its own key"):
        dbmove.read_backup(data, "a-long-backup-password")
    crypto.forget()


def test_the_shares_survive_a_master_key_change(admin, user, vault_key, tmp_path, capsys):
    from itfactory import __main__ as cli
    accounts(admin, user)
    with session() as s:
        keys.give_vault_key(s, "jeremie")
        texts = keys.make_shares(s, "jeremie", ["a", "b", "c"])
        s.commit()
    new_file = tmp_path / "new.key"
    new_file.write_text(crypto.new_key())
    cli.change_master_key(type("A", (), {"new_key_file": str(new_file)})())
    new = crypto.parse_key(new_file.read_text())
    assert crypto.box().key_id == crypto.Box(new).key_id
    with session() as s:
        assert keys.open_with_shares(s, texts[:2]) == (new, vault_key)
    assert first_bytes("account_password", "secret") == {b"\x02"}  # the vault values did not move
    crypto.forget()


def db_engine():
    from itfactory import db
    return db.db.engine
