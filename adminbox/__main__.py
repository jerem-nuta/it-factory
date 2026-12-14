"""Commands: python -m adminbox <command>."""

import argparse
import getpass
import json
import os
import secrets
import sys
import time
import urllib.request

from . import __version__, config, crypto, db, dbmove


def _ready():
    engine = db.connect()
    db.migrate(engine)
    db.check_key(engine)
    return engine


def serve(_):
    from . import serve as s
    last = None
    for n in range(30):  # the database may still be starting
        try:
            s.main()
            return
        except Exception as e:
            from sqlalchemy.exc import OperationalError
            if not isinstance(e, OperationalError):
                raise
            last = e
            print(f"Waiting for the database ({n + 1}/30)", file=sys.stderr, flush=True)
            time.sleep(2)
    raise last


def new_key(_):
    print(crypto.new_key())


def set_emergency_password(a):
    from .core import record, succeeded
    from .routes.sign_in import set_emergency
    _ready()
    password = secrets.token_urlsafe(18)
    if a.ask:
        password = getpass.getpass("New emergency password, at least 16 characters: ")
        if len(password) < 16:
            sys.exit("Too short.")
    with db.session() as s:
        set_emergency(s, password, not a.off)
        succeeded(s, "local|emergency")  # wrong passwords tried before do not count any more
        record(s, "server administrator", "", "Emergency account turned off" if a.off else "Emergency password changed", "", "From the command line")
        s.commit()
    if a.off:
        print("The emergency account is off.")
    elif not a.ask:
        print(f"User name: emergency\nPassword:  {password}\nKeep it in a safe place. It is not shown again.")


def backup(a):
    engine = _ready()
    password = os.environ.get("BACKUP_PASSWORD") or getpass.getpass("Backup password, at least 12 characters: ")
    if len(password) < 12:
        sys.exit("The backup password needs at least 12 characters.")
    data = dbmove.backup(engine, password)
    if a.file == "-":
        sys.stdout.buffer.write(data)
    else:
        with os.fdopen(os.open(a.file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(data)
        print(f"Saved in {a.file}, {len(data)} bytes.")


def restore(a):
    engine = _ready()
    data = sys.stdin.buffer.read() if a.file == "-" else open(a.file, "rb").read()
    password = os.environ.get("BACKUP_PASSWORD") or getpass.getpass("Backup password: ")
    with engine.connect() as c:
        has = not dbmove.empty(c)
    if has and not a.replace:
        sys.exit("This Adminbox already has content. Add --replace to replace all of it.")
    counts = dbmove.restore(engine, data, password)
    print(f"Restored: {sum(counts.values())} rows in {len(counts)} tables.")


def move(a):
    """The same move as in the Database page."""
    engine = _ready()
    target = os.environ.get("TARGET_DATABASE_URL") or sys.exit("Set TARGET_DATABASE_URL first.")
    steps = dbmove.check(target, True)
    for x in steps:
        print(f"{x['t']}: {x['s']}")
    if not all(x["ok"] for x in steps):
        sys.exit("The target is not ready. Nothing was copied.")
    counts = dbmove.copy(engine, target)
    print(f"Copied and compared: {sum(counts.values())} rows in {len(counts)} tables. Adminbox still uses the old database.")


def check_database(a):
    """Compares the number of rows and the checksums of two databases."""
    engine = _ready()
    with engine.connect() as c:
        for name, (n, h) in dbmove.fingerprint(c).items():
            print(f"{name:18} {n:6} rows  {h[:16]}")


def change_master_key(a):
    engine = _ready()
    with open(a.new_key_file, encoding="ascii") as f:
        new = crypto.Box(crypto.parse_key(f.read()))
    stored = db._read()
    n = dbmove.change_key(engine, crypto.box(), new)
    crypto._box = new
    if stored:
        db._write(stored)
    print(f"{n} secrets encrypted again. Now put the new key in place of the old one on the server, and start Adminbox.")


def from_strongbox(a):
    """After scripts/from-strongbox.sh restored the database of Strongbox 1.0c or older: make it readable by Adminbox."""
    engine = db.connect()
    db.migrate(engine)  # the key check comes after: the content is still under the old key
    with open(a.old_key_file, encoding="ascii") as f:
        old = crypto.parse_key(f.read())
    n = dbmove.from_strongbox(engine, old, crypto.box())
    db.check_key(engine)
    print(f"{n} rows encrypted again with the key of Adminbox. Everything from Strongbox is in Adminbox. Everyone signs in again.")


def healthcheck(_):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{config.LISTEN_HTTP}/health", timeout=4) as r:
            json.load(r)
    except Exception as e:
        sys.exit(f"Not healthy: {e}")


def host(_):
    """Print the address of Adminbox as General settings has it (1.8b), so scripts follow a change made in the web page."""
    from .core import get_setting

    db.connect()
    with db.session() as s:
        print(get_setting(s, "host", {}).get("name") or config.HOST)


def main():
    p = argparse.ArgumentParser(prog="adminbox", description=f"Adminbox {__version__}")
    sub = p.add_subparsers(required=True, metavar="command")

    def add(name, f, help):
        x = sub.add_parser(name, help=help)
        x.set_defaults(run=f)
        return x

    add("serve", serve, "run the web application")
    add("new-key", new_key, "print a new master key")
    x = add("set-emergency-password", set_emergency_password, "turn on the emergency account with a new random password")
    x.add_argument("--ask", action="store_true", help="choose the password yourself")
    x.add_argument("--off", action="store_true", help="turn the emergency account off")
    x = add("backup", backup, "save everything in one file protected by a password")
    x.add_argument("file", help="file to write, or - for standard output")
    x = add("restore", restore, "replace everything with the content of a backup file")
    x.add_argument("file", help="file to read, or - for standard input")
    x.add_argument("--replace", action="store_true", help="agree to lose the present content")
    add("copy-database", move, "copy everything into the empty database given by TARGET_DATABASE_URL")
    add("check-database", check_database, "count the rows and print a checksum of every table")
    x = add("change-master-key", change_master_key, "encrypt every secret again with another key")
    x.add_argument("new_key_file")
    x = add("from-strongbox", from_strongbox, "make a restored Strongbox 1.0c database readable by Adminbox")
    x.add_argument("old_key_file", help="the master key of Strongbox, such as /etc/strongbox/master.key")
    add("host", host, "print the address of Adminbox, as General settings has it")
    add("healthcheck", healthcheck, "used by Docker")
    a = p.parse_args()
    try:
        a.run(a)
    except (crypto.KeyProblem, RuntimeError, ValueError) as e:
        sys.exit(f"Error: {e}")
    except Exception as e:
        from .net import Refused
        if isinstance(e, Refused):
            sys.exit(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()
