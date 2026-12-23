"""Commands: python -m itfactory <command>."""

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
        has = not dbmove.untouched(c)
    if has and not a.replace:
        sys.exit("This IT Factory already has content. Add --replace to replace all of it.")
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
    print(f"Copied and compared: {sum(counts.values())} rows in {len(counts)} tables. IT Factory still uses the old database.")


def use_database(a):
    """2.3b: from its next start, this IT Factory uses the database given on standard input (ha.sh to-external).

    The CAs that check the new server are written here first, as the page wrote them on the server that moved (they
    come from the database in use now); then the new one must answer. With --check, only that: nothing else changes.
    """
    from sqlalchemy import text

    from .routes.settings import ca_bundle
    dsn = sys.stdin.readline().strip()
    if not dsn.startswith(("postgresql://", "postgresql+psycopg://")):
        sys.exit("Not the address of a PostgreSQL database.")
    db.connect()
    with db.session() as s:
        ca_bundle(s)
    try:
        with db.make_engine(dsn, timeout=6).connect() as c:
            c.execute(text("SELECT 1"))
    except Exception as e:  # noqa: BLE001  the reason, without the address and its password
        sys.exit(f"The new database does not answer from here: {type(e).__name__}. Its pg_hba.conf and its firewall must let this server in.")
    if a.check:
        print("The new database answers from here.")
        return
    db._write({"current": dsn, "has_previous": False})
    print("IT Factory here uses the new database from its next start.")


def check_database(a):
    """Compares the number of rows and the checksums of two databases."""
    engine = _ready()
    with engine.connect() as c:
        for name, (n, h) in dbmove.fingerprint(c).items():
            print(f"{name:18} {n:6} rows  {h[:16]}")


def change_master_key(a):
    engine = _ready()
    with open(a.new_key_file, encoding="ascii") as f:
        raw = crypto.parse_key(f.read())
    new = crypto.Box(raw, vault=crypto.load_vault())  # 2.4b: the vault key does not change; what it sealed stays as it is
    stored = db._read()
    n = dbmove.change_key(engine, crypto.box(), new)
    crypto._box = new
    from . import keys
    with db.session() as s:  # 2.4b: the copy kept for the key shares, sealed again with the new master key: the shares stay good
        if keys.reseal_escrow(s, master=raw):
            s.commit()
    if stored:
        db._write(stored)
    print(f"{n} secrets encrypted again. Now put the new key in place of the old one on the server, and start IT Factory.")


def healthcheck(_):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{config.LISTEN_HTTP}/health", timeout=4) as r:
            json.load(r)
    except Exception as e:
        sys.exit(f"Not healthy: {e}")


def host(_):
    """Print the address of IT Factory as General settings has it (1.8b), so scripts follow a change made in the web page."""
    from .core import get_setting

    db.connect()
    with db.session() as s:
        print(get_setting(s, "host", {}).get("name") or config.HOST)


def library_links(_):
    """2.7b: does each project site of the Software library still have its files, where IT Factory asks for them? Nothing is kept."""
    from . import libversions
    db.connect()
    with db.session() as s:
        bad = libversions.links(s, lambda x: print(x, flush=True))
    sys.exit(f"{bad} to look at: send these lines to who makes IT Factory." if bad else 0)


def standby_note(a):
    """Called by scripts/standby.sh after each copy sent to server B (2.0): shown in Administration, Replication."""
    from . import replication
    _ready()
    with db.session() as s:
        replication.standby_note(s, a.ok, a.to, a.mode, a.detail)
        s.commit()


def s3_export(_):
    """Send an encrypted export to S3 now, with the settings of Administration, Replication."""
    from . import replication
    _ready()
    r = replication.export_now("server administrator")
    print(f"Sent {r['key']}, {r['size']} bytes" + (f"; {r['deleted']} older deleted." if r["deleted"] else "."))


def _bucket():
    """The bucket of the settings, or of S3_ENDPOINT, S3_BUCKET, S3_ACCESS_KEY, S3_SECRET_KEY (a new server, still empty)."""
    from . import replication, s3, web
    if os.environ.get("S3_ENDPOINT"):
        db.connect()
        with db.session() as s:
            cas = web.published_cas(s) if not os.environ.get("S3_CA_FILE") else open(os.environ["S3_CA_FILE"]).read()
        return s3.Bucket(os.environ["S3_ENDPOINT"], os.environ.get("S3_BUCKET", ""), os.environ.get("S3_ACCESS_KEY", ""), os.environ.get("S3_SECRET_KEY", ""),
                         os.environ.get("S3_REGION", "us-east-1"), cas), replication.prefix({"prefix": os.environ.get("S3_PREFIX", "")})
    _ready()
    with db.session() as s:
        cfg, _ = replication.s3_settings(s)
        return replication.bucket(s), replication.prefix(cfg)


def s3_list(_):
    """List the exports in the bucket, oldest first."""
    b, pre = _bucket()
    for o in b.list(pre + "it-factory-"):
        print(f"{o['at']}  {o['size']:>12}  {o['key']}")


def s3_get(a):
    """Download one export, to restore it with: itfactory restore FILE --replace."""
    b, _ = _bucket()
    data = b.get(a.name)
    with os.fdopen(os.open(a.file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
        f.write(data)
    print(f"Saved in {a.file}, {len(data)} bytes. Restore it with: python -m itfactory restore {a.file} --replace")


def copies(_):
    """The copies of IT Factory that use this database, and their versions."""
    from . import replication
    db.connect()
    with db.session() as s:
        for x in replication.copies(s):
            print(f"{x['name']:<30} {x['v']:<8} {'alive' if x['alive'] else 'stopped'}, last seen {x['seen']}{'  (this one)' if x['me'] else ''}")


def ha_checks(s) -> list[tuple[str, str, str]]:
    """2.3: what check.sh says of several servers on one database: [(ok | no | info, what, why)]."""
    import datetime as dt

    from sqlalchemy import func, select, text

    from . import replication, tasks
    from .routes import pitr
    from .tables import Task, now
    out = []
    every = replication.copies(s)
    cs = [x for x in every if not x["waits"]]  # 2.5e: with two servers, the one that follows is stopped until a failover
    alive = [x for x in cs if x["alive"]]
    if wait := [x["name"] for x in every if x["waits"]]:
        out.append(("info", f"{', '.join(wait)} follows: IT Factory is stopped there until a failover", ""))
    if len(cs) <= 1:
        out.append(("info", "one IT Factory server uses this database", ""))
    else:
        gone = [x["name"] for x in cs if not x["alive"]]
        out.append(("no" if gone else "ok", "every IT Factory server is heard of", f"not heard of for 3 minutes: {', '.join(gone)}" if gone else ""))
        vs = sorted({x["v"] for x in alive})
        out.append(("ok" if len(vs) == 1 else "no", "every server runs the same version", "" if len(vs) == 1 else
                    ", ".join(f"{x['name']} {x['v']}" for x in alive) + " (during an update, one at a time, this is expected)"))
    size, more = db.pool_sizes()
    most = int(s.execute(text("SHOW max_connections")).scalar() or 100)
    need = max(1, len(alive)) * (size + more) + 10  # and a few for psql, backups, the flows receiver
    out.append(("ok" if need <= most else "no", "the connections of every server fit in PostgreSQL",
                f"{max(1, len(alive))} server(s) at {size} + {more} need {need}, PostgreSQL allows {most}: set ITFACTORY_DB_POOL and ITFACTORY_DB_OVERFLOW lower in .env"
                if need > most else ""))
    ro = s.execute(text("SELECT pg_is_in_recovery()")).scalar()
    out.append(("no" if ro else "ok", "the database takes changes", "it is a standby: IT Factory must not run here before a failover" if ro else ""))
    lost = s.execute(select(Task.kind, func.count()).where(Task.state == "lost", Task.ended > now() - dt.timedelta(days=1)).group_by(Task.kind)).all()
    out.append(("info" if lost else "ok", "no task lost in the last day",
                ("lost because their server stopped: " + ", ".join(f"{n} {tasks.WORDS.get(k, k)}" for k, n in lost)) if lost else ""))
    if pitr.state().get("on"):  # 2.5f: Restore to any minute, where the database takes changes
        at, bad = s.execute(text("SELECT last_archived_time, last_failed_time FROM pg_stat_archiver")).one()
        good = at is not None and (bad is None or at > bad)
        out.append(("ok" if good else "no", "the changes reach the bucket of Restore to any minute",
                    "" if good else ("the last one was refused at " + bad.strftime("%Y-%m-%d %H:%M") if bad else "none yet") + ": Maintenance, Restore to any minute"))
    return out


def ha_status(_):
    """2.3: one line per check, for scripts/check.sh: ok|no|info, a tab, what, a tab, why."""
    db.connect()
    with db.session() as s:
        for st, what, why in ha_checks(s):
            print(f"{st}\t{what}\t{why}")


def registry_files(_) -> None:
    """2.7b: write the files of the container registry now (scripts/setup-registry.sh)."""
    from . import registry
    db.connect()
    with db.session() as s:
        registry.write(s)
        s.commit()


def keeper_run(args) -> None:
    """2.4b: python -m itfactory keeper: the keeper container of a read-only server. No database, no network, no key on disk."""
    from . import config, keeper
    keeper.serve(args.socket or config.KEEPER_SOCKET)


def https_cert(_) -> None:
    """2.4b: the certificate of this server's page, public: a new read-only server trusts it (scripts/ha.sh readonly-add)."""
    from .core import get_setting
    db.connect()
    with db.session() as s:
        cert = get_setting(s, "tls").get("cert", "")
    if not cert:
        raise SystemExit("No HTTPS certificate yet: open General settings once.")
    print(cert.strip())


def readonly_identity(args) -> None:
    """2.4b: on a new read-only server: its identity key (it signs its asks), root only; prints the public part."""
    import base64

    from cryptography.hazmat.primitives import serialization

    from . import keys
    priv = keys.identity()
    pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    fd = os.open(args.file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    with os.fdopen(fd, "wb") as f:
        f.write(pem)
    print(base64.b64encode(keys.pub_raw(priv.public_key())).decode())


def readonly_add(args) -> None:
    """2.4b: on the primary, from scripts/ha.sh readonly-add: the read-only server is known, with the public part of its identity key."""
    import base64
    import re

    from sqlalchemy import select

    from .tables import ReadonlyServer
    if not re.match(r"^[a-z][a-z0-9-]{0,31}$", args.name) or len(base64.b64decode(args.idpub)) != 32:
        raise SystemExit("A name such as mirror-1, and the 32 bytes of its identity key in base64.")
    db.connect()
    with db.session() as s:
        x = s.scalars(select(ReadonlyServer).where(ReadonlyServer.name == args.name)).first() or ReadonlyServer(name=args.name, address=args.ip)
        x.address, x.idpub, x.slot, x.by = args.ip, args.idpub, "ro_" + args.name.replace("-", "_"), args.by[:320]
        x.meta = {**(x.meta or {}), "site": args.site, "dns": args.dns, "auto": args.auto == "yes"}
        s.add(x)
        from .core import record
        record(s, args.by or "scripts/ha.sh", "", "Read-only server added", args.name, f"{args.ip}, {args.site}, {args.dns}")
        s.commit()
    print(f"{args.name} is known on the primary: its asks are checked with its identity key.")


def readonly_remove(args) -> None:
    """2.4b: on the primary, from scripts/ha.sh readonly-remove: the read-only server and its asks are forgotten."""
    from sqlalchemy import delete

    from .tables import ReadonlyAsk, ReadonlyServer
    db.connect()
    with db.session() as s:
        s.execute(delete(ReadonlyAsk).where(ReadonlyAsk.server == args.name))
        n = s.execute(delete(ReadonlyServer).where(ReadonlyServer.name == args.name)).rowcount
        if n:
            from .core import record
            record(s, args.by or "scripts/ha.sh", "", "Read-only server removed", args.name, "")
        s.commit()
    print(f"{args.name} is forgotten on the primary." if n else f"No read-only server is called {args.name}.")


def flows_run(_):
    """The receiver of the hit logs of Flow Network Security: the container it-factory-flows (Compose profile flows)."""
    from . import flows
    flows.main()


def flows_health(_):
    """Used by Docker in the container it-factory-flows: alive if it counted in the last minute."""
    from . import flows
    sys.exit(0 if flows.healthy() else 1)


def flows_settings(a):
    """Show the setting of Flow logs and what the receiver last saw; change who is read and how long totals are kept."""
    import ipaddress

    from . import core, flows
    db.connect()
    with db.session() as s:
        cfg = {**flows.DEFAULTS, **core.get_setting(s, "flows")}
        changed = False
        if a.allow is not None:
            try:
                cfg["allow"] = sorted({str(ipaddress.ip_address(x)) for x in a.allow})
            except ValueError as e:
                raise ValueError(f"{e}: give the addresses of the Prism Centrals, such as 10.68.40.53.") from None
            changed = True
        for k, v in (("on", True if a.on else False if a.off else None), ("vm", a.vm), ("day", a.day)):
            if v is not None:
                cfg[k], changed = v, True
        if not 1 <= int(cfg["vm"]) <= 31 or not 7 <= int(cfg["day"]) <= 400:
            raise ValueError("Detail per VM: 1 to 31 days. Totals per day: 7 to 400 days.")
        if changed:
            core.put_setting(s, "flows", cfg)
            s.commit()
        st = flows.merged(flows.statuses(s))
    if a.addresses:  # 2.3: for scripts/setup-flows.sh firewall: "fw on" or "fw off", then one allowed address a line
        print("fw " + ("on" if cfg.get("fw") else "off"))
        for ip in cfg["allow"]:
            print(ip)
        return
    print(f"Flow logs {'on' if cfg['on'] else 'off'}; read from: {', '.join(cfg['allow']) or 'nobody yet'}; "
          f"detail per VM {cfg['vm']} days, totals per day {cfg['day']} days.")
    if st:
        print(f"Last minute at {st['at']}: {st['rate']} lines a second (peak {st['peak']}), {st['lines']} lines since {st['since']}, "
              f"{st['bad']} not understood, {st['others']} from other addresses{' (last ' + st['lastOther'] + ')' if st['lastOther'] else ''}.")
        for ip, x in sorted(st.get("senders", {}).items()):
            print(f"  {ip}: last line {x['last']}, {x['n']} lines, {x['bad']} not understood")
    else:
        print("The receiver has not reported yet: is the profile flows on? sudo bash scripts/setup-flows.sh")


def version_check(a) -> None:
    """2.3: before a standby takes over (standby.sh failover, ha.sh), check that this IT Factory can open the database.

    Exit 0: same version, or the database is older (it is upgraded at start; on a standby, only once it is promoted).
    Exit 3: the database was upgraded by a newer IT Factory: install that version on this server first.
    """
    from . import db as dbm
    engine = dbm.make_engine(dbm.current_dsn())
    try:
        word, have, mine = dbm.compare(engine)
    finally:
        engine.dispose()
    print({"same": f"Same version: the database is at {have}, as this IT Factory ({__version__}).",
           "older": f"The database is at {have}; IT Factory {__version__} upgrades it to {mine} when it starts.",
           "empty": "The database is empty: IT Factory creates its tables when it starts.",
           "newer": f"The database is at {have}, newer than IT Factory {__version__} ({mine}): install the same version on this server first."}[word])
    if word == "newer":
        sys.exit(3)


def prism_check(_):
    """2.5a: each Prism Central answers for every address IT operations uses. It reads only."""
    from . import prismcheck
    prismcheck.main()


def take_work(_):
    """2.5f: on a server that stepped aside (aside.py), when the one that took its work is lost for good."""
    from . import aside
    db.connect()
    with db.session() as s:
        was = aside.take(s)
        s.commit()
    if not was:
        raise SystemExit("This server did not step aside: nothing to take back.")
    print(f"{tasks_me()} has the work again, with its own data: what was changed on {was.get('name')} since {str(was.get('since', ''))[:16].replace('T', ' ')} is not here.\n"
          "IT Factory starts here within a minute, and the moving address comes back with it. If the other server comes back, it steps aside.")


def red_open(_):
    """2.6d: the last way, when no member of the red team can sign in any more: on the console of the server, as root (scripts/red.sh open)."""
    from . import red
    db.connect()
    with db.session() as s:
        was = red.console_open(s)
        s.commit()
    print("IT Factory is open again. Activity and syslog say: Opened again on the console." if was else "IT Factory is not closed by the red team: nothing to do.")


def red_status(_):
    """2.6d: closed by the red team or not, for scripts/red.sh status. Never the reason."""
    from . import red
    db.connect()
    with db.session() as s:
        st = red.state(s)
    print(f"Closed by the red team since {st.get('at', '')}: {red.menu_label(st.get('menu', ''))}, by {st.get('byName', '')}." if st.get("on") else "Open.")


def tasks_me() -> str:
    """The name of this server."""
    from . import tasks
    return tasks.me()


def forget_server(a):
    """2.5f: a server was removed on purpose: nothing says any more that it is not heard of. For scripts/ha.sh remove."""
    from .core import get_setting, put_setting
    db.connect()
    with db.session() as s:
        seen = get_setting(s, "copies")
        left = {k: v for k, v in seen.items() if k.lower() != a.name.lower()}
        if left != seen:
            put_setting(s, "copies", left)
            s.commit()


def drill_marks(_):
    """2.5f: marks in the database until it is lost; then the number of the last one committed. For scripts/ha.sh drill."""
    from . import drill
    print(f"LAST {drill.write(db.connect(), say=lambda: print('MARKS', flush=True))}", flush=True)


def drill_mark(a):
    """2.5f: the mark found where changes are taken now. For scripts/ha.sh drill."""
    from . import drill
    print(f"MARK {drill.read(db.connect(), a.wait)}", flush=True)


def main():
    p = argparse.ArgumentParser(prog="itfactory", description=f"IT Factory {__version__}")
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
    x = add("use-database", use_database, "use the database given on standard input from the next start (2.3b, every server)")
    x.add_argument("--check", action="store_true", help="only check that it answers from here")
    add("check-database", check_database, "count the rows and print a checksum of every table")
    x = add("change-master-key", change_master_key, "encrypt every secret again with another key")
    x.add_argument("new_key_file")
    add("host", host, "print the address of IT Factory, as General settings has it")
    add("healthcheck", healthcheck, "used by Docker")
    add("prism-check", prism_check, "2.5a: ask each Prism Central what IT operations needs; reads only, prints no name")
    x = add("standby-note", standby_note, "used by scripts/standby.sh: keep what happened to the last copy sent to the standby server")
    x.add_argument("--ok", action="store_true")
    x.add_argument("--to", default="")
    x.add_argument("--mode", default="restore", choices=["restore", "keep"])
    x.add_argument("--detail", default="")
    add("s3-export", s3_export, "send an encrypted export to S3 now")
    add("s3-list", s3_list, "list the exports in the S3 bucket")
    x = add("s3-get", s3_get, "download one export from the S3 bucket")
    x.add_argument("name", help="its name, as s3-list shows it")
    x.add_argument("file", help="file to write")
    add("copies", copies, "list the copies of IT Factory that use this database")
    add("registry-files", registry_files, "used by scripts/setup-registry.sh: writes the settings of the container registry")
    add("library-links", library_links, "ask every project site of the Software library if its files are still at their address; nothing is kept")
    add("ha-status", ha_status, "used by scripts/check.sh: the checks of several servers on one database")
    add("version-check", version_check, "check that this version can open the database (exit 3 when the database is newer)")
    add("red-open", red_open, "2.6d: open IT Factory again after the red button, from the console of the server (scripts/red.sh open)")
    add("red-status", red_status, "2.6d: closed by the red team or not (scripts/red.sh status)")
    add("take-work", take_work, "2.5f: on a server that stepped aside, when the other one is lost for good: the work comes back here")
    x = add("forget-server", forget_server, "2.5f: used by scripts/ha.sh remove: a server that was removed is not missing")
    x.add_argument("name", help="its name")
    add("drill-marks", drill_marks, "2.5f: used by scripts/ha.sh drill: marks in the database until it is lost")
    x = add("drill-mark", drill_mark, "2.5f: used by scripts/ha.sh drill: the mark found where changes are taken now")
    x.add_argument("--wait", type=float, default=0, help="seconds to try again while the database does not answer")
    add("flows", flows_run, "receive the hit logs of Flow Network Security (the container it-factory-flows)")
    add("https-cert", https_cert, "2.4b: print the certificate of this server's page (public), for a new read-only server")
    x = add("readonly-identity", readonly_identity, "2.4b: make the identity key of a new read-only server, print its public part")
    x.add_argument("file", help="where to write it, root only (/etc/it-factory/readonly/identity.pem)")
    x = add("readonly-add", readonly_add, "2.4b: on the primary: a read-only server is known (scripts/ha.sh readonly-add)")
    for a_ in ("name", "ip", "site", "idpub", "dns", "auto"):
        x.add_argument(a_)
    x.add_argument("--by", default="", help="who asked it")
    x = add("readonly-remove", readonly_remove, "2.4b: on the primary: a read-only server is forgotten (scripts/ha.sh readonly-remove)")
    x.add_argument("name")
    x.add_argument("--by", default="", help="who asked it")
    x = add("keeper", keeper_run, "2.4b: the keeper of a read-only server: the vault key in a process of its own")
    x.add_argument("socket", nargs="?", default="", help="its Unix socket (default /run/keeper/keeper.sock)")
    add("flows-health", flows_health, "used by Docker in the container it-factory-flows")
    x = add("flows-settings", flows_settings, "show or change who Flow logs reads, and how long totals are kept")
    x.add_argument("--allow", nargs="*", metavar="ADDRESS", help="the addresses of the Prism Centrals to read (replaces the list)")
    x.add_argument("--on", action="store_true")
    x.add_argument("--off", action="store_true")
    x.add_argument("--vm", type=int, help="days of detail per VM (by hour), 1 to 31")
    x.add_argument("--day", type=int, help="days of totals per day, 7 to 400")
    x.add_argument("--addresses", action="store_true", help="print the firewall switch and the allowed addresses, for scripts")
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
