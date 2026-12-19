#!/usr/bin/env bash
# 2.5f: Restore to any minute (Maintenance, Restore to any minute). pgBackRest keeps a full backup each week, a
# differential each night, and every change (WAL) as it happens, in one bucket of Nutanix Objects, encrypted (AES-256).
# The database that comes with IT Factory only (one, two or three servers); with your own PostgreSQL, back it up there.
#
# The page runs these through the updater of the server that holds the moving address (scripts/ha.sh pitr-*):
#   on                 the bucket and its keys (a one-shot file of the page), pgBackRest on every server, archiving on
#                      (PostgreSQL restarts once), the first full backup
#   off                archiving off on every server; what is in the bucket stays
#   backup full|diff   now
#   restore WHEN       WHEN in UTC (2026-12-16T09:41:00Z): into a new database beside the one in use, never over it
#   keep | switch | drop   that restored database: a backup file in backups/ (and for the page), everyone on it, or gone
# The timer it-factory-pitr runs "scheduled" each night on every server: the one whose PostgreSQL takes changes backs up.
# "status" writes /etc/it-factory/pitr.json, which the updater gives to the page.
#   sudo bash scripts/pitr.sh status
# The server is lost: scripts/rebuild.sh on a new VM, then "minute" in place of "export". It runs:
#   sudo bash scripts/pitr.sh recover   the last second of the bucket into this IT Factory (its keys are in the break-glass file)
set -euo pipefail
# shellcheck disable=SC2034  # read by ha.sh, sourced here for its functions only (never exported: backup.sh and
HA_LIB=1                     # restore.sh run ha.sh as a script)
# shellcheck source=scripts/ha.sh
. "$(dirname "$0")/ha.sh"   # get, set_env, die, steps, step, secret, on, hajson, ha3, dc, pg_exec, pl_who, up_ok
PBDIR=${PITR_DIR:-/etc/it-factory/pgbackrest}     # pgbackrest.conf and the CAs: /etc/pgbackrest in PostgreSQL's containers
REPO=${PITR_REPO:-/etc/it-factory/pitr-repo.env}  # root only: the bucket, its keys and the pass of the encryption
STATUS=${PITR_STATUS:-/etc/it-factory/pitr.json}  # what the page shows (the updater reads it)
UNITS=${PITR_UNITS:-/etc/systemd/system}
STANZA=it-factory SCOPE=it-factory   # the stanza of pgBackRest; the cluster of Patroni (three servers)
ARCHIVE_CMD="pgbackrest --stanza=$STANZA archive-push %p"
ARCHIVE_WAIT=60s     # a change is in the bucket within a minute, also when little is written (PostgreSQL gives a WAL file when it is full)
PG_UID=${PITR_PG_UID:-999}   # postgres, in the images of PostgreSQL (Debian)
RVOL=it-factory_pitr RNAME=it-factory-pitr   # the restored database: its volume and its container
MINUTES=${PITR_MINUTES:-/var/lib/it-factory-updates/minutes}   # the backup files of a minute that the page gives, one day
APP_GID=10001                # the group IT Factory runs as: it reads those files, nobody else does
SKIP=(--exclude-table-data=session --exclude-table-data=login_attempt --exclude-table-data=sso_state)   # as backup.sh
# One or two servers: the database has no way out (docker-compose.yml), and keeps none, except to the bucket, through a relay of IT Factory.
WAY=${PITR_WAY:-/etc/it-factory/compose-pitr.yml}
WAY_NET=198.18.76.0/28 WAY_REST=198.18.76.8/29 WAY_IP=198.18.76.2   # no LAN has these addresses (RFC 2544), and they stay inside this server

rv() { grep -E "^$1=" "$REPO" 2> /dev/null | tail -1 | cut -d= -f2- || true; }   # one value of the bucket's file
pitr_on() { [ -s "$REPO" ]; }

pg_mode() {  # builtin (one or two servers), patroni (three) or external (your own PostgreSQL)
  if ha3; then echo patroni
  elif [[ ",$(get COMPOSE_PROFILES)," == *,builtin-db,* ]]; then echo builtin
  else echo external; fi
}

# pgBackRest and psql run in the container of PostgreSQL here, as its own user.
pgbr() { if ha3; then dc exec -T pg pgbackrest --stanza="$STANZA" "$@"; else docker compose exec -T -u postgres db pgbackrest --stanza="$STANZA" "$@"; fi; }
db_sql() {  # SQL: as the superuser of the PostgreSQL here, through its socket
  if ha3; then pg_exec psql -X -q -At -U postgres -h "$PGRUN" -d itfactory -c "$1"
  else docker compose exec -T db psql -X -q -At -U itfactory -d itfactory -c "$1"; fi
}
primary_here() { [ "$(db_sql 'select pg_is_in_recovery()' 2> /dev/null)" = f ]; }
pg_image() { if ha3; then get PATRONI_IMAGE | grep . || echo it-factory-patroni:local; else get POSTGRES_IMAGE | grep . || echo postgres:18; fi; }

# ---------- the way out of the database: to the bucket, and to nothing else (one or two servers; with three, PostgreSQL is on the network of its server)

way_out() {  # the relay (itfactory/bucketway.py), and the name of Objects that leads to it from the database; taken by the next "docker compose up -d db"
  local host port cur
  host=$(rv ENDPOINT) port=$(rv PORT)
  (umask 022; cat > "$WAY.new" << EOF
# Written by scripts/pitr.sh (Maintenance, Restore to any minute). The database has no way out, except to its bucket, through this relay.
# Listed in COMPOSE_FILE in .env. Turn it off takes it out.
services:
  bucket:
    image: \${ITFACTORY_IMAGE:-it-factory:local}
    profiles: [builtin-db]
    restart: unless-stopped
    init: true
    entrypoint: ["python", "-m", "itfactory.bucketway"]
    command: []
    environment:
      BUCKET_HOST: "$host"
      BUCKET_PORT: "${port:-443}"
    networks:
      default: {}      # to Nutanix Objects
      bucket:          # the database
        ipv4_address: $WAY_IP
    read_only: true
    cap_drop: [ALL]
    sysctls:
      net.ipv4.ip_unprivileged_port_start: "0"
    security_opt: ["no-new-privileges:true"]
    healthcheck:
      test: ["CMD", "python", "-m", "itfactory.bucketway", "alive"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    stop_grace_period: 3s
    logging:
      driver: json-file
      options: { max-size: 10m, max-file: "2" }
  db:
    depends_on: [bucket]
    networks: [database, bucket]
    extra_hosts: ["$host:$WAY_IP"]
networks:
  bucket:
    internal: true
    driver_opts:
      com.docker.network.bridge.inhibit_ipv4: "true"   # the server itself has no address there either
    ipam:
      config:
        - subnet: $WAY_NET
          ip_range: $WAY_REST
EOF
  )
  mv -f "$WAY.new" "$WAY"
  cur=$(get COMPOSE_FILE)
  cur=${cur:-docker-compose.yml}
  [[ ":$cur:" == *":$WAY:"* ]] || set_env COMPOSE_FILE "$cur:$WAY"
}

way_off() {  # [--force-recreate | leave]: the relay goes, and the database starts again without it (leave: it stops, this server is removed)
  if [[ ":$(get COMPOSE_FILE):" == *":$WAY:"* ]]; then
    docker compose --profile builtin-db rm -sf bucket > /dev/null 2>&1 || true
    set_env COMPOSE_FILE "$(tr ':' '\n' <<< "$(get COMPOSE_FILE)" | grep -vxF "$WAY" | paste -sd: -)"
  fi
  rm -f "$WAY"
  if [ "${1:-}" = leave ]; then docker compose --profile builtin-db rm -sf db > /dev/null 2>&1 || true
  elif [ "$(pg_mode)" = builtin ]; then docker compose up -d "$@" db > /dev/null; fi
  docker network rm it-factory_bucket > /dev/null 2>&1 || true
}

way_args() {  # the restored minute has the same way: to the bucket only
  WAY_ARGS=()
  if [ -f "$WAY" ] && docker network inspect it-factory_bucket > /dev/null 2>&1; then WAY_ARGS=(--network it-factory_bucket --add-host "$(rv ENDPOINT):$WAY_IP"); fi
  if ha3; then WAY_ARGS=(--network host); fi   # as PostgreSQL under Patroni: the network of its server (it listens on its socket only)
}

# ---------- the settings of pgBackRest on one server

repo_save() {  # the JSON of the page on standard input: checked, then kept root only ($REPO) with the CAs ($PBDIR/ca.crt)
  install -d -m 700 -o "$PG_UID" -g "$PG_UID" "$PBDIR"
  python3 -c '
import json, os, re, sys
d = json.load(sys.stdin)
pat = {"ENDPOINT": r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", "PORT": r"[0-9]{1,5}", "REGION": r"[a-z0-9-]{1,32}",
       "BUCKET": r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", "ACCESS": r"[A-Za-z0-9+/=_.-]{1,128}", "SECRET": r"[A-Za-z0-9+/=_.-]{1,256}",
       "PASS": r"[a-f0-9]{64}"}
vals = {k: str(d.get(k.lower(), "")) for k in pat}
bad = [k for k, p in pat.items() if not re.fullmatch(p, vals[k])]
if bad:
    sys.exit("The page gave a value that is not right: " + ", ".join(b.lower() for b in bad) + ".")
if re.fullmatch(r"[0-9.]+", vals["ENDPOINT"]):
    sys.exit("Give the name of Nutanix Objects, as in its certificate, not its address.")
ca = str(d.get("ca", ""))
if "-----BEGIN CERTIFICATE-----" not in ca:
    sys.exit("The page gave no CA to check Nutanix Objects with.")
old = os.umask(0o077)
with open(sys.argv[1] + ".new", "w") as f:
    f.write("".join(f"{k}={v}\n" for k, v in vals.items()))
with open(sys.argv[2] + ".new", "w") as f:
    f.write(ca.strip() + "\n")
os.umask(old)
' "$REPO" "$PBDIR/ca.crt"
  chown "$PG_UID:$PG_UID" "$PBDIR/ca.crt.new"
  mv -f "$REPO.new" "$REPO"
  mv -f "$PBDIR/ca.crt.new" "$PBDIR/ca.crt"
}

conf_write() {  # pgbackrest.conf from the bucket ($REPO) and the PostgreSQL of this server; the same on every server
  local data user port
  if ha3; then data=$PGDATA_HA user=postgres; else data=/var/lib/postgresql/18/docker user=itfactory; fi
  port=$(rv PORT)
  install -d -m 700 -o "$PG_UID" -g "$PG_UID" "$PBDIR"
  (umask 077; {
    echo "# Written by scripts/pitr.sh (Maintenance, Restore to any minute). Root and PostgreSQL only."
    echo "[global]"
    echo "repo1-type=s3"
    echo "repo1-s3-endpoint=$(rv ENDPOINT)"
    [ "${port:-443}" = 443 ] || echo "repo1-storage-port=$port"
    echo "repo1-s3-bucket=$(rv BUCKET)"
    echo "repo1-s3-region=$(rv REGION)"
    echo "repo1-s3-key=$(rv ACCESS)"
    echo "repo1-s3-key-secret=$(rv SECRET)"
    echo "repo1-s3-uri-style=path"
    echo "repo1-storage-verify-tls=y"
    echo "repo1-storage-ca-file=/etc/pgbackrest/ca.crt"
    echo "repo1-path=/it-factory"
    echo "repo1-retention-full-type=time"
    echo "repo1-retention-full=30"
    echo "repo1-cipher-type=aes-256-cbc"
    echo "repo1-cipher-pass=$(rv PASS)"
    echo "start-fast=y"
    echo "compress-type=zst"
    echo "process-max=2"
    echo "archive-timeout=120"
    echo "archive-push-queue-max=2GB"   # the bucket out of reach for long: WAL let go past 2 GB, never a full disk
    echo "log-level-console=info"
    echo "log-level-file=off"
    echo
    echo "[$STANZA]"
    echo "pg1-path=$data"
    echo "pg1-user=$user"
    echo "pg1-socket-path=$PGRUN"
  } > "$PBDIR/pgbackrest.conf.new")
  chown "$PG_UID:$PG_UID" "$PBDIR/pgbackrest.conf.new"
  mv -f "$PBDIR/pgbackrest.conf.new" "$PBDIR/pgbackrest.conf"
  if [ "$(pg_mode)" = builtin ]; then way_out; elif [ -e "$WAY" ]; then way_off; fi   # Add two servers: PostgreSQL has another network now
}

image_build() {  # builtin: it-factory-pg:local, PostgreSQL of IT Factory with pgBackRest, from the image in use
  local base
  base=$(get POSTGRES_IMAGE)
  if [ -z "$base" ] || [ "$base" = it-factory-pg:local ]; then base=$(get POSTGRES_BASE); fi
  base=${base:-postgres:18}
  docker build -q -t it-factory-pg:local --build-arg "BASE=$base" addons/pgbackrest > /dev/null ||
    die "The image of PostgreSQL with pgBackRest could not be built on $(hostname -s): it needs the Debian packages of PostgreSQL (addons/pgbackrest/Dockerfile)."
  set_env POSTGRES_BASE "$base"
  set_env POSTGRES_IMAGE it-factory-pg:local
}

timer_on() {  # each night on this server: scripts/pitr.sh scheduled (it backs up only where PostgreSQL takes changes)
  cat > "$UNITS/it-factory-pitr.service" << EOF
[Unit]
Description=IT Factory: Restore to any minute, the nightly backup (pgBackRest)
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/usr/bin/bash $PWD/scripts/pitr.sh scheduled
TimeoutStartSec=6h
EOF
  cat > "$UNITS/it-factory-pitr.timer" << 'EOF'
[Unit]
Description=IT Factory: Restore to any minute, each night

[Timer]
OnCalendar=*-*-* 01:30:00
RandomizedDelaySec=20min
Persistent=true

[Install]
WantedBy=timers.target
EOF
  systemctl daemon-reload > /dev/null 2>&1 || true
  systemctl enable --now it-factory-pitr.timer > /dev/null 2>&1 || true
}

timer_off() {
  systemctl disable --now it-factory-pitr.timer > /dev/null 2>&1 || true
  rm -f "$UNITS/it-factory-pitr.service" "$UNITS/it-factory-pitr.timer"
  systemctl daemon-reload > /dev/null 2>&1 || true
}

bundle() {  # what another server needs, as one JSON on standard output: the bucket's file and the CAs
  python3 -c 'import json, sys; print(json.dumps({"repo": open(sys.argv[1]).read(), "ca": open(sys.argv[2]).read()}))' "$REPO" "$PBDIR/ca.crt"
}

setup_here() {  # the settings, the image (builtin), the timer; with a builtin standby, its archiving too (it may be promoted)
  local _
  conf_write
  if ! ha3; then
    image_build
    if [ "$(db_sql 'select pg_is_in_recovery()' 2> /dev/null)" = t ]; then
      # A standby cannot run ALTER SYSTEM: the same two lines, in the file ALTER SYSTEM writes, read when it starts
      # (and kept when it is promoted). Archiving begins only if it becomes the primary.
      docker compose exec -T -u postgres db sh -c 'f=$PGDATA/postgresql.auto.conf; sed -i "/^archive_mode\|^archive_command\|^archive_timeout/d" "$f"
        printf "archive_mode = '"'on'"'\narchive_command = '"'%s'"'\narchive_timeout = '"'%s'"'\n" "$1" "$2" >> "$f"' sh "$ARCHIVE_CMD" "$ARCHIVE_WAIT"
    fi
    docker compose up -d --force-recreate db > /dev/null   # the image with pgBackRest, the settings read again
  fi
  timer_on
  wait_pg 60 || true
  for _ in $(seq 1 10); do pgbr info > /dev/null 2>&1 && break; sleep 2; done   # the way to the bucket has just started
  status_write   # what the page of this server shows the day it has the work
}

r_setup() {  # remote-pitr-setup: the bundle on standard input
  need_root
  install -d -m 700 -o "$PG_UID" -g "$PG_UID" "$PBDIR"
  python3 -c '
import json, os, sys
d = json.load(sys.stdin)
os.umask(0o077)
open(sys.argv[1] + ".new", "w").write(d["repo"])
open(sys.argv[2] + ".new", "w").write(d["ca"])
' "$REPO" "$PBDIR/ca.crt"
  chown "$PG_UID:$PG_UID" "$PBDIR/ca.crt.new"
  mv -f "$REPO.new" "$REPO"
  mv -f "$PBDIR/ca.crt.new" "$PBDIR/ca.crt"
  setup_here
  echo "pgBackRest is set on $(hostname -s)."
}

# ---------- archiving, the stanza, the backups

# Under Patroni, each server reads a new setting at its next look, up to 10 seconds later, and only then says that its PostgreSQL must restart:
# "restart --pending" before that restarts nothing, and says nothing. So: wait until each one that runs has said it.
pl_restart() {  # SETTING VALUE: every PostgreSQL restarts once, and has it
  local _ run=0 wait=0
  for _ in $(seq 1 30); do
    read -r run wait <<< "$(pl | python3 -c 'import json, sys
on = [m for m in json.load(sys.stdin) if m.get("State") in ("running", "streaming", "in archive recovery")]
print(len(on), sum(bool(m.get("Pending restart")) for m in on))' 2> /dev/null || echo "0 0")"
    if [ "$run" -gt 0 ] && [ "$run" = "$wait" ]; then break; fi
    if [ "$run" -gt 0 ] && [ "$wait" = 0 ] && [ "$(db_sql "show $1" 2> /dev/null)" = "$2" ]; then return 0; fi   # it was so already
    sleep 3
  done
  pg_exec patronictl restart "$SCOPE" --force --pending > /dev/null || return 1
  wait_pg 120 || return 1
  [ "$(db_sql "show $1" 2> /dev/null)" = "$2" ]
}

archive_on() {  # from the server that runs the op: every PostgreSQL archives (it restarts once)
  if ha3; then
    pg_exec patronictl edit-config "$SCOPE" --force -s "postgresql.parameters.archive_mode='on'" -s "postgresql.parameters.archive_timeout=$ARCHIVE_WAIT" \
      -s "postgresql.parameters.archive_command=$ARCHIVE_CMD" > /dev/null || die "Patroni did not take the settings of archiving."
    pl_restart archive_mode on || die "Patroni did not restart PostgreSQL with archiving on."
  else
    db_sql "ALTER SYSTEM SET archive_mode = 'on'" > /dev/null
    db_sql "ALTER SYSTEM SET archive_command = '$ARCHIVE_CMD'" > /dev/null
    db_sql "ALTER SYSTEM SET archive_timeout = '$ARCHIVE_WAIT'" > /dev/null
    docker compose up -d --force-recreate db > /dev/null   # the image with pgBackRest; archive_mode is read at the start
  fi
  wait_pg 120 || die "PostgreSQL did not come back after its restart: sudo docker compose ps, and Maintenance, Logs."
}

wait_pg() {  # SECONDS: PostgreSQL here answers, and one PostgreSQL takes changes
  local _
  for _ in $(seq 1 $(( $1 / 3 ))); do
    if db_sql 'select 1' > /dev/null 2>&1; then
      if ! ha3 || [ -n "$(pl_who Leader)" ]; then return 0; fi
    fi
    sleep 3
  done
  return 1
}

stanza_ready() {  # where PostgreSQL takes changes: the stanza made, or brought to a new database (Add two servers, a rebuild)
  local out
  out=$(pgbr check 2>&1) && return 0
  case "$out" in
    *"[055]"* | *"missing stanza path"*) pgbr stanza-create > /dev/null ;;
    *"[028]"* | *"do not match the database"*) pgbr stanza-upgrade > /dev/null ;;   # the earlier backups stay, 30 days
    *) die "pgBackRest: $(grep -m1 -E 'ERROR' <<< "$out" | cut -c1-300)" ;;
  esac
  out=$(pgbr check 2>&1) || die "pgBackRest: $(grep -m1 -E 'ERROR' <<< "$out" | cut -c1-300)"
}

do_backup() {  # full|diff, here (where PostgreSQL takes changes); full when none was made yet
  local kind=$1 out
  stanza_ready
  [ "$kind" = full ] || [ -n "$(last_full)" ] || kind=full
  out=$(pgbr --type="$kind" backup 2>&1) || die "pgBackRest did not end the $kind backup: $(grep -m1 -E 'ERROR' <<< "$out" | cut -c1-300)"
  echo "The $kind backup is in the bucket $(rv BUCKET)."
}

do_flush() { pgbr check > /dev/null 2>&1 || true; }   # the changes of this very moment go to the bucket (it closes the WAL file in use)

last_full() {  # the unix time of the last full backup, or nothing
  pgbr info --output=json 2> /dev/null | python3 -c '
import json, sys
try:
    b = [x for x in json.load(sys.stdin)[0]["backup"] if x["type"] == "full"]
except (ValueError, IndexError, KeyError):
    b = []
print(max((x["timestamp"]["stop"] for x in b), default=""))' 2> /dev/null || true
}

on_leader() {  # OP ARG...: a pitr op where PostgreSQL takes changes (here, or the leader of Patroni)
  local op=$1 name ip _
  shift
  if ! ha3 || primary_here; then "do_$op" "$@"; return; fi
  name=$(pl_who Leader)
  [ -n "$name" ] || die "PostgreSQL has no leader now: wait a minute, then try again."
  read -r ip _ <<< "$(hajson get "$name")"
  [ -n "$ip" ] || die "$name leads PostgreSQL but is not in the list of servers."
  on "$ip" "remote-pitr-$op" "$@"
}

status_set() {  # KEY JSON|"": one part of what the page shows ($STATUS); "" takes it out
  python3 -c '
import json, os, sys
path, key, value = sys.argv[1:4]
try:
    d = json.load(open(path))
except (OSError, ValueError):
    d = {}
d.pop(key, None)
if value:
    d[key] = json.loads(value)
with open(path + ".new", "w") as f:
    json.dump(d, f, indent=1)
os.chmod(path + ".new", 0o644)
os.replace(path + ".new", path)
' "$STATUS" "$1" "${2:-}"
}

status_write() {  # pgbackrest info, made short, for the page ($STATUS); "checked" is kept from the last verify, "copy" and "switched" too
  local info
  info=$(pgbr info --output=json 2> /dev/null) || info='[]'
  python3 -c '
import datetime as dt, json, os, sys
path, bucket, endpoint, checked = sys.argv[1:5]
try:
    old = json.load(open(path))
except (OSError, ValueError):
    old = {}
try:
    s = json.loads(sys.stdin.read())[0]
except (ValueError, IndexError):
    s = {}
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
backups = [{"label": b["label"], "type": b["type"], "start": iso(b["timestamp"]["start"]), "stop": iso(b["timestamp"]["stop"]),
            "size": b["info"]["size"], "stored": b["info"]["repository"]["delta"], "db": b["database"]["id"]} for b in s.get("backup", [])]
out = {"on": True, "bucket": bucket, "endpoint": endpoint, "at": iso(dt.datetime.now(dt.timezone.utc).timestamp()),
       "state": (s.get("status") or {}).get("message", "no answer from the bucket"), "backups": backups[-60:],
       "from": backups[0]["stop"] if backups else "", "stored": sum(b["stored"] for b in backups),
       "checked": json.loads(checked) if checked else old.get("checked", {})}
out |= {k: old[k] for k in ("copy", "switched") if old.get(k)}
tmp = path + ".new"
with open(tmp, "w") as f:
    json.dump(out, f, indent=1)
os.chmod(tmp, 0o644)
os.replace(tmp, path)
' "$STATUS" "$(rv BUCKET)" "$(rv ENDPOINT)" "${1:-}" <<< "$info"
  systemctl start --no-block it-factory-updater.service > /dev/null 2>&1 || true   # the page sees it at once
}

# ---------- the ops of the page

op_on() {
  need_root
  local js mine ip ips m
  m=$(pg_mode)
  [ "$m" != external ] || die "IT Factory uses your own PostgreSQL: back it up there. Restore to any minute is for the database that comes with IT Factory."
  js=$(secret s3 "bucket and its keys")
  read -ra ips <<< "$(hajson ips)"
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}' || true)
  steps "Keeps the bucket and its keys on every server" "Adds pgBackRest to PostgreSQL" "Turns archiving on (PostgreSQL restarts once)" \
        "Makes the first full backup" "Checks it"
  step 1 "Keeps the bucket and its keys on every server"
  ARMED="" OTHERS=("${ips[@]}") MINE=$mine
  trap '[ "$?" = 0 ] || undo_on' EXIT
  printf '%s' "$js" | repo_save
  conf_write
  step 2 "Adds pgBackRest to PostgreSQL"
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] && continue
    bundle | on "$ip" remote-pitr-setup || die "$(hajson whois "$ip") ($ip) could not take pgBackRest: Maintenance, Logs. Nothing was turned on."
  done
  if ! ha3; then image_build; fi
  timer_on
  step 3 "Turns archiving on (PostgreSQL restarts once)"
  ARMED=1
  archive_on
  up_ok 180 || echo "IT Factory is slow to answer after the restart of PostgreSQL."
  step 4 "Makes the first full backup"
  on_leader backup full
  step 5 "Checks it"
  status_write
  python3 -c 'import json, sys; s = json.load(open(sys.argv[1])); print("RESULT " + json.dumps({"on": True, "backups": len(s["backups"]), "state": s["state"]}))' "$STATUS"
  trap - EXIT
}

undo_on() {  # Turn it on stopped: archiving off again, nothing kept (the reason was said just before)
  local ip
  if [ -n "${ARMED:-}" ]; then archive_reset > /dev/null 2>&1 || true; fi
  for ip in "${OTHERS[@]}"; do [ "$ip" = "${MINE:-}" ] || on "$ip" remote-pitr-off > /dev/null 2>&1 || true; done
  off_here > /dev/null 2>&1 || true
  echo "Restore to any minute stays off: nothing was kept." >&2
}

archive_reset() {  # archiving off where PostgreSQL takes changes (it restarts once)
  if ha3; then
    pg_exec patronictl edit-config "$SCOPE" --force -s postgresql.parameters.archive_mode=null -s postgresql.parameters.archive_command=null \
      -s postgresql.parameters.archive_timeout=null > /dev/null
    pl_restart archive_mode off || true
  elif [ "$(pg_mode)" = builtin ]; then
    db_sql "ALTER SYSTEM RESET archive_mode" > /dev/null
    db_sql "ALTER SYSTEM RESET archive_command" > /dev/null
    db_sql "ALTER SYSTEM RESET archive_timeout" > /dev/null
    way_off --force-recreate
  fi
  wait_pg 120 || true
}

op_off() {
  need_root
  local ip mine ips
  pitr_on || die "Restore to any minute is not on."
  read -ra ips <<< "$(hajson ips)"
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}' || true)
  steps "Turns archiving off (PostgreSQL restarts once)" "Stops the nightly backups on every server"
  step 1 "Turns archiving off (PostgreSQL restarts once)"
  archive_reset
  step 2 "Stops the nightly backups on every server"
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] && continue
    on "$ip" remote-pitr-off || echo "$(hajson whois "$ip") ($ip) did not answer: on it, sudo systemctl disable --now it-factory-pitr.timer"
  done
  off_here
  echo "Archiving is off. The backups stay in the bucket until you remove them in Nutanix Objects."
  echo 'RESULT {"on": false}'
}

off_here() {  # [leave]: the timer, the keys of the bucket, and (builtin standby) the two lines of archiving
  timer_off
  if [ "$(pg_mode)" = builtin ] && [ "$(db_sql 'select pg_is_in_recovery()' 2> /dev/null)" = t ]; then
    docker compose exec -T -u postgres db sh -c 'sed -i "/^archive_mode\|^archive_command\|^archive_timeout/d" "$PGDATA/postgresql.auto.conf"'
  fi
  [ ! -e "$WAY" ] || way_off ${1:+"$1"}
  rm -f "$REPO" "$PBDIR/pgbackrest.conf"
  printf '{"on": false}\n' > "$STATUS"
  chmod 644 "$STATUS"
}

op_backup() {
  need_root
  local kind=${1:-}
  [[ "$kind" =~ ^(full|diff)$ ]] || die "A backup is full or diff."
  pitr_on || die "Restore to any minute is not on."
  steps "Makes the $kind backup" "Reads the bucket"
  step 1 "Makes the $kind backup"
  on_leader backup "$kind"
  step 2 "Reads the bucket"
  status_write
  echo "RESULT {\"backup\": \"$kind\"}"
}

restore_dir() {  # SH: a command as root in a short container on the restored volume (/restore)
  docker run --rm -u 0 -v "$RVOL:/restore" --entrypoint sh "$(pg_image)" -c "$1"
}

copy_up() {  # the restored database answers (its container started again if the server restarted)
  local _
  docker volume inspect "$RVOL" > /dev/null 2>&1 || die "There is no restored database: restore a minute first."
  docker start "$RNAME" > /dev/null 2>&1 || true
  for _ in $(seq 1 600); do
    [ "$(docker exec -u postgres "$RNAME" psql -X -q -At -h /restore -U itfactory -d itfactory -c 'select pg_is_in_recovery()' 2> /dev/null)" = f ] && return 0
    if [ "$(docker inspect -f '{{.State.Running}}' "$RNAME" 2> /dev/null)" != true ]; then
      if grep -q "before configured recovery target was reached" <<< "$(docker logs "$RNAME" 2>&1)"; then
        drop_copy
        die "The changes in the bucket end before that minute: choose an earlier one (the page shows the last change archived)."
      fi
      die "The restored database stopped: $(docker logs --tail 3 "$RNAME" 2>&1 | tr '\n' ' ' | cut -c1-300)"
    fi
    sleep 3
  done
  die "The restored database did not end its replay in 30 minutes: sudo docker logs $RNAME"
}

restored_into() {  # WHEN|last: pgBackRest puts the files of that second in $RVOL, beside the database in use, then they open there
  local when=$1 img until
  img=$(pg_image)
  until=(--type=default)   # every change of the bucket: the last second
  [ "$when" = last ] || until=(--type=time "--target=${when:0:10} ${when:11:8}+00" --target-action=promote)
  docker volume create "$RVOL" > /dev/null
  restore_dir "chown postgres:postgres /restore && install -d -o postgres -g postgres -m 700 /restore/pgdata
printf '%s\n' \"listen_addresses = ''\" \"unix_socket_directories = '/restore'\" \"hba_file = '/restore/hba.conf'\" \"ident_file = '/restore/ident.conf'\" \\
  \"hot_standby = off\" \"archive_mode = off\" \"ssl = off\" \"shared_buffers = 256MB\" \"max_connections = 20\" > /restore/pitr.conf
echo 'local all all trust' > /restore/hba.conf
: > /restore/ident.conf
echo '$when' > /restore/when
chown postgres:postgres /restore/pitr.conf /restore/hba.conf /restore/ident.conf /restore/when"
  way_args
  docker run --rm -u "$PG_UID" "${WAY_ARGS[@]}" -v "$RVOL:/restore" -v "$PBDIR:/etc/pgbackrest:ro,z" --entrypoint pgbackrest "$img" \
    --stanza="$STANZA" --pg1-path=/restore/pgdata "${until[@]}" --archive-mode=off restore > /dev/null ||
    { drop_copy; die "pgBackRest could not restore $when: Maintenance, Logs."; }
}

opens() {  # the files of $RVOL replay the changes and open, on a socket of their own
  # Its own settings on the command line, which win over the ones copied with the files (port, archiving, TLS, memory).
  way_args
  docker run -d --name "$RNAME" -u "$PG_UID" "${WAY_ARGS[@]}" -v "$RVOL:/restore" -v "$PBDIR:/etc/pgbackrest:ro,z" --shm-size 256m \
    --label it-factory=pitr --entrypoint postgres "$(pg_image)" -D /restore/pgdata -c config_file=/restore/pitr.conf -c listen_addresses= \
    -c unix_socket_directories=/restore -c archive_mode=off -c hot_standby=off -c ssl=off -c shared_buffers=256MB \
    -c shared_preload_libraries= > /dev/null
  copy_up
}

op_restore() {
  need_root
  local when=${1:-} range n
  [[ "$when" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || die "Give the minute in UTC, such as 2026-12-16T09:41:00Z."
  pitr_on || die "Restore to any minute is not on."
  steps "Reads the backup before that minute" "Restores it into a new database, beside the one in use" "Replays the changes until that minute" \
        "Opens it and counts" "Ready to compare"
  step 1 "Reads the backup before that minute"
  range=$(pgbr info --output=json 2> /dev/null | python3 -c '
import datetime as dt, json, sys
when = dt.datetime.fromisoformat(sys.argv[1].replace("Z", "+00:00")).timestamp()
b = json.load(sys.stdin)[0].get("backup", [])
first = min((x["timestamp"]["stop"] for x in b), default=None)
if first is None:
    print("There is no backup in the bucket yet.")
elif when < first:
    print("The oldest point is " + dt.datetime.fromtimestamp(first, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") + ": choose a later minute.")
elif when > dt.datetime.now(dt.timezone.utc).timestamp():
    print("That minute is still to come.")' "$when" 2>&1) || range="The bucket could not be read."
  [ -z "$range" ] || die "$range"
  on_leader flush
  drop_copy
  step 2 "Restores it into a new database, beside the one in use"
  restored_into "$when"
  step 3 "Replays the changes until that minute"
  opens
  step 4 "Opens it and counts"
  n=$(counts) || die "The restored database cannot be read: Maintenance, Logs."
  status_set copy "{\"when\": \"$when\", \"counts\": $n, \"at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"}"
  echo "RESULT {\"restored\": \"$when\", \"counts\": $n}"
  step 5 "Ready to compare"
  echo "$when is restored beside the database in use: compare, then keep it as a backup file, switch to it, or drop it."
}

counts() {  # what the page compares, as JSON
  docker exec -u postgres "$RNAME" psql -X -q -At -h /restore -U itfactory -d itfactory -c \
    "select json_build_object('account', (select count(*) from account), 'element', (select count(*) from element),
     'demand', (select count(*) from demand), 'audit', (select count(*) from audit))"
}

keep_file() {  # the restored database as a file of backups/ (as backup.sh makes them): its path
  local when file
  copy_up
  when=$(docker exec "$RNAME" cat /restore/when)
  file="backups/it-factory-minute-${when:0:10}-${when:11:2}${when:14:2}${when:17:2}.dump"
  install -d -m 700 backups
  (umask 077; docker exec -u postgres "$RNAME" pg_dump -h /restore -U itfactory -d itfactory --format=custom "${SKIP[@]}" > "$file.part")
  docker exec -i -u postgres "$RNAME" pg_restore --list < "$file.part" > /dev/null || { rm -f "$file.part"; die "The file of the restored database cannot be read."; }
  mv -f "$file.part" "$file"
  echo "$file"
}

op_keep() {
  need_root
  local file
  steps "Writes the restored database into backups/" "Gives it to the page"
  step 1 "Writes the restored database into backups/"
  file=$(keep_file)
  step 2 "Gives it to the page"
  if [ -d "$(dirname "$MINUTES")" ]; then
    install -d -m 750 -g "$APP_GID" "$MINUTES"
    old_minutes
    install -m 640 -g "$APP_GID" "$file" "$MINUTES/$(basename "$file")"
  fi
  echo "Saved: $PWD/$file ($(stat -c %s "$file") bytes). sudo bash scripts/restore.sh $file puts it back."
  echo "RESULT {\"file\": \"$file\"}"
}

op_switch() {
  need_root
  local file before
  steps "Writes the restored database into backups/" "Saves the database in use (backup.sh)" "Puts the restored one in its place (everyone signs in again)" \
        "Drops the restored database" "Checks it"
  step 1 "Writes the restored database into backups/"
  file=$(keep_file)
  step 2 "Saves the database in use (backup.sh)"
  before=$(bash scripts/backup.sh 2>&1 | sed -n 's#^Saved: \(.*\) (.*#\1#p') || true
  [ -n "$before" ] || die "backup.sh did not save the database in use: nothing was changed. The restored database stays."
  step 3 "Puts the restored one in its place (everyone signs in again)"
  bash scripts/restore.sh "$file" --yes > /dev/null || die "restore.sh did not put $file back. The database in use was saved first: $before"
  step 4 "Drops the restored database"
  drop_copy
  step 5 "Checks it"
  up_ok 180 || die "IT Factory does not answer after the switch: Maintenance, Logs. The database before is in $before"
  status_set switched "{\"when\": \"$(sed -E 's#.*minute-([0-9-]{10})-([0-9]{2})([0-9]{2})([0-9]{2})\.dump#\1T\2:\3:\4Z#' <<< "$file")\", \"before\": \"${before#"$PWD"/}\", \"at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"}"
  echo "Everyone works on the restored minute now. The database before is in $before (restore.sh puts it back)."
  echo "RESULT {\"file\": \"$file\", \"before\": \"${before#"$PWD"/}\"}"
}

drop_copy() {
  docker rm -f "$RNAME" > /dev/null 2>&1 || true
  docker volume rm -f "$RVOL" > /dev/null 2>&1 || true
  [ ! -s "$STATUS" ] || status_set copy ""
}

old_minutes() { [ ! -d "$MINUTES" ] || find "$MINUTES" -maxdepth 1 -name 'it-factory-minute-*.dump' -mmin +1440 -delete; }   # the page gives them one day

op_drop() {
  need_root
  steps "Drops the restored database"
  step 1 "Drops the restored database"
  drop_copy
  echo 'RESULT {"dropped": true}'
}

# ---------- each night (the timer), and after Add two servers or a rebuild

bucket_read() {  # every file of the bucket is read back, as JSON for the page: ok, and the backups with a damaged file.
  local out rc=0      # verify ends well even when it finds one (tried with 2.50): its words say it
  out=$(pgbr verify --output=text 2>&1) || rc=$?
  python3 -c '
import datetime as dt, json, re, sys
rc, out = sys.argv[1], sys.stdin.read()
at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
bad = sorted(set(re.findall(r"backup: (\S+), status: invalid", out)))
print(json.dumps({"at": at, "ok": rc == "0" and not re.search(r"^ *status: error|status: invalid|ERROR", out, re.M), "bad": bad}))' "$rc" <<< "$out"
}

scheduled() {
  pitr_on || exit 0
  [ "$(pg_mode)" != external ] || { timer_off; exit 0; }
  if primary_here; then
    local kind=diff full
    full=$(last_full)
    if [ -z "$full" ] || [ $(( $(date +%s) - ${full%.*} )) -gt "${PITR_WEEK:-$(( 6 * 86400 + 12 * 3600 ))}" ]; then kind=full; fi
    do_backup "$kind"
    if [ "$kind" = full ]; then   # each week, every file of the bucket is read back and checked
      status_write "$(bucket_read)"
    else
      status_write
    fi
  else
    sleep "${PITR_WAIT:-1800}"   # the backup ends on the server that makes it; this one reads the bucket after
    status_write
  fi
  old_minutes
  # A restored database left for more than two days goes.
  if docker volume inspect "$RVOL" > /dev/null 2>&1; then
    local made
    made=$(date -d "$(docker volume inspect -f '{{.CreatedAt}}' "$RVOL")" +%s 2> /dev/null || date +%s)
    [ $(( $(date +%s) - made )) -lt 172800 ] || drop_copy
  fi
}

after_move() {  # a new database here (Add two servers, a rebuild): the settings for it on every server, then a full backup
  pitr_on || return 0
  local ip mine ips
  read -ra ips <<< "$(hajson ips)"
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}' || true)
  conf_write
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] && continue
    bundle | on "$ip" remote-pitr-setup > /dev/null || echo "$(hajson whois "$ip") ($ip) did not take pgBackRest: Maintenance, Restore to any minute, Turn it on again."
  done
  if ha3; then
    pg_exec patronictl edit-config "$SCOPE" --force -s "postgresql.parameters.archive_mode='on'" -s "postgresql.parameters.archive_timeout=$ARCHIVE_WAIT" \
      -s "postgresql.parameters.archive_command=$ARCHIVE_CMD" > /dev/null 2>&1 || true
    pl_restart archive_mode on || die "Patroni did not restart PostgreSQL with archiving on."
  fi
  on_leader backup full > /dev/null || echo "The first full backup of the new database did not end: Maintenance, Restore to any minute, Back up now."
  status_write
}

# ---------- the server is lost: a new one, from the bucket alone

ask() {  # VARIABLE QUESTION [DEFAULT]: the variable already set (unattended), or the answer typed
  local v=${!1:-}
  if [ -z "$v" ]; then read -rp "$2${3:+ [$3]}: " v; v=${v:-${3:-}}; fi
  printf '%s' "$v"
}
hidden() { local v; read -rsp "$1: " v; echo >&2; printf '%s' "$v"; }   # never shown, never kept

recover() {  # [WHEN]: the last second of the bucket, or WHEN, into this IT Factory; everything in it now is replaced
  need_root
  local when=${1:-last} url host port bucket region access ca secret pass n file
  [ "$when" = last ] || [[ "$when" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || die "Give the minute in UTC, such as 2026-12-16T09:41:00Z, or nothing for the last second."
  [ "$(pg_mode)" = builtin ] || die "It is for one server with the database that comes with IT Factory: scripts/rebuild.sh makes it. Add the other servers after."
  ! pitr_on || die "Restore to any minute is on here already: use its page in Maintenance."
  echo "The bucket of Restore to any minute, as the break-glass file says it."
  url=$(ask PITR_ENDPOINT "Its address, such as https://objects.emeagso2026.local")
  [[ "$url" =~ ^https://([A-Za-z0-9.-]+)(:([0-9]{1,5}))?/?$ ]] || die "Give the address as https://name (HTTPS only)."
  host=${BASH_REMATCH[1]} port=${BASH_REMATCH[3]:-443}
  bucket=$(ask PITR_BUCKET "The bucket" "it-factory-pitr")
  region=$(ask PITR_REGION "Its region" "us-east-1")
  access=$(ask PITR_ACCESS "The access key")
  ca=$(ask PITR_CA "The CA certificate of Objects, a PEM file on this server (Enter: Objects has a public certificate)" "/etc/pki/tls/certs/ca-bundle.crt")
  [ -s "$ca" ] || die "$ca does not exist or is empty."
  secret=$(hidden "The secret key of that access key")
  pass=$(hidden "The key of the encryption of the bucket (64 letters a to f and digits)")
  trap '[ "$?" = 0 ] || { drop_copy; off_here; } > /dev/null 2>&1' EXIT   # nothing half done is kept
  H=$host P=$port B=$bucket R=$region A=$access C=$ca python3 -c '
import json, os, sys
e, (secret, lock) = os.environ, sys.stdin.read().split("\n")[:2]
print(json.dumps({"endpoint": e["H"], "port": e["P"], "region": e["R"], "bucket": e["B"], "access": e["A"], "secret": secret, "pass": lock, "ca": open(e["C"]).read()}))' \
    <<< "$secret
$pass" | repo_save
  secret="" pass=""
  conf_write
  echo "PostgreSQL with pgBackRest is being built (a few minutes the first time)."
  image_build
  docker compose up -d --force-recreate db > /dev/null
  wait_pg 120 || die "PostgreSQL did not come back: sudo docker compose ps"
  grep -q 'full backup' <<< "$(pgbr info 2>&1)" || die "The bucket did not give its backups: its address, its keys, its CA or the key of its encryption is not right."
  drop_copy
  echo "pgBackRest restores $([ "$when" = last ] && echo "the last second of the bucket" || echo "$when")."
  restored_into "$when"
  opens
  if [ "$when" = last ]; then   # the second of the last change that came back
    when=$(docker exec -u postgres "$RNAME" psql -X -q -At -h /restore -U itfactory -d itfactory -c \
      "select to_char(coalesce(pg_last_xact_replay_timestamp(), now()) at time zone 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"')")
    docker exec "$RNAME" sh -c "echo '$when' > /restore/when"
  fi
  n=$(counts) || die "The restored database cannot be read."
  echo "Restored until $when (UTC): $(python3 -c 'import json, sys; d = json.loads(sys.argv[1]); print(", ".join(f"{d[k]} {w}" for k, w in (("account", "vault accounts"), ("element", "components"), ("demand", "IT demands"), ("audit", "lines of Activity"))))' "$n")."
  [ "$(ask PITR_YES "Replace everything in this IT Factory with it? Type yes")" = yes ] || die "Nothing was replaced."
  file=$(keep_file)
  bash scripts/restore.sh "$file" --yes > /dev/null || die "restore.sh did not put $file back."
  drop_copy
  off_here
  trap - EXIT
  echo "This IT Factory is the one of $when (UTC). Its file is $PWD/$file."
  echo "Restore to any minute is off here: turn it on again in Maintenance, with the same bucket. Its older backups stay 30 days."
}

case "${1:-}" in
  on) op_on ;;
  off) op_off ;;
  backup) shift; op_backup "$@" ;;
  restore) shift; op_restore "$@" ;;
  keep) op_keep ;;
  switch) op_switch ;;
  drop) op_drop ;;
  status) pitr_on || die "Restore to any minute is not on."; status_write; cat "$STATUS" ;;
  scheduled) scheduled ;;
  after-move) after_move ;;
  join) shift; need_root; pitr_on || exit 0; is_v4 "${1:-}" || die "Not an address."; bundle | on "$1" remote-pitr-setup ;;
  remote-pitr-setup) r_setup ;;
  remote-pitr-backup) shift; need_root; do_backup "$@" ;;
  remote-pitr-flush) need_root; do_flush ;;
  recover) shift; recover "$@" ;;
  remote-pitr-off) need_root; off_here ;;
  remote-pitr-leave) need_root; off_here leave ;;
  *) echo "Usage: sudo bash scripts/pitr.sh status | backup full|diff | restore WHEN | keep | switch | drop | off | recover [WHEN] (the rest is for the page)" >&2; exit 2 ;;
esac
