#!/usr/bin/env bash
# Streaming replication of the built-in PostgreSQL to a second server (2.0: designs 2 and 3, DEPLOYMENT.md Part 5).
# Server B gets every change of server A within a second, over TLS. Its IT Factory stays stopped until a failover.
#
#   On server A, the one in use:        sudo bash scripts/replica.sh primary
#   On server B, then:                  sudo bash scripts/replica.sh standby
#   On either, to see where it stands:  sudo bash scripts/replica.sh status
#   On server B, when A is lost:        sudo bash scripts/standby.sh failover
#   On server A, to stop it:            sudo bash scripts/replica.sh off
#   With your own PostgreSQL:           sudo bash scripts/replica.sh grant   (prints what the DBA runs)
# 2.3b: Deployment and recovery (scripts/ha.sh) runs the same without questions: REPLICA_B, REPLICA_A, REPLICA_PWFILE,
# REPLICA_PW, REPLICA_DBPW and REPLICA_YES=yes give the answers.
set -euo pipefail
cd "$(dirname "$0")/.."
DIR=/etc/it-factory/replication            # certificates, pg_hba.conf and the role of this server
OVR=/etc/it-factory/compose-replication.yml
SLOT=itfactory_b
die() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "Run it with sudo."
[ -f .env ] || die "Run scripts/setup.sh first."
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }
set_env() { if grep -qE "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
add_file() { local cur; cur=$(get COMPOSE_FILE); cur=${cur:-docker-compose.yml}; [[ ":$cur:" == *":$1:"* ]] || set_env COMPOSE_FILE "$cur:$1"; }
drop_file() { local cur; cur=$(get COMPOSE_FILE); [ -n "$cur" ] && set_env COMPOSE_FILE "$(echo "$cur" | tr ':' '\n' | grep -vxF "$1" | paste -sd:)"; return 0; }
ip_ok() { [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; }
sql() { docker compose exec -T db psql -U itfactory -d itfactory -v ON_ERROR_STOP=1 -Atq "$@"; }
builtin() { [[ ",$(get COMPOSE_PROFILES)," == *",builtin-db,"* ]]; }
role() { cat "$DIR/role" 2>/dev/null || true; }
IMAGE=$(get POSTGRES_IMAGE); IMAGE=${IMAGE:-postgres:18}
PGDATA_IN=/var/lib/postgresql/18/docker  # where postgres:18 keeps its files, on the volume it-factory_db18

wait_db() {
  for _ in $(seq 1 60); do
    [ "$(docker compose ps --format '{{.Health}}' db 2>/dev/null)" = healthy ] && return 0
    sleep 2
  done
  die "The database did not start: sudo docker compose logs --tail 50 db"
}

primary() {
  builtin || die "Streaming replication here is for the built-in database. With your own PostgreSQL, use its replication (Patroni): DEPLOYMENT.md, Part 5."
  [ -n "$(docker compose ps -q db)" ] || die "Start IT Factory first: sudo docker compose up -d"
  [ "$(role)" = standby ] && die "This server is a standby. Run this on server A."
  B=${REPLICA_B:-}
  [ -n "$B" ] || read -rp "Address of server B (its IP address): " B
  ip_ok "$B" || die "$B is not an IP address."
  MINE=$(hostname -I | awk '{print $1}')
  A=${REPLICA_A:-}
  [ -n "$A" ] || read -rp "Address of this server that server B reaches [$MINE]: " A
  A=${A:-$MINE}
  ip_ok "$A" || die "$A is not an IP address."
  NET=$(docker network inspect -f '{{range .IPAM.Config}}{{.Subnet}} {{end}}' it-factory_database 2>/dev/null | awk '{print $1}')
  [ -n "$NET" ] || die "The network it-factory_database was not found. Start IT Factory first."

  install -d -m 755 "$DIR"
  if [ ! -s "$DIR/server.key" ] || ! grep -q "IP Address:$A$" <<< "$(openssl x509 -in "$DIR/server.crt" -noout -ext subjectAltName 2>/dev/null)"; then
    # The certificate of this server for replication only. Server B checks it (verify-full): nobody can stand in for A.
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 3650 -subj "/CN=it-factory-replication" \
      -addext "subjectAltName=IP:$A" -keyout "$DIR/server.key" -out "$DIR/server.crt" 2>/dev/null
  fi
  cat > "$DIR/pg_hba.conf" <<EOF
# Written by scripts/replica.sh primary. Who may connect to the database of IT Factory:
local   all          all                          trust          # tools inside the container (backup.sh, restore.sh)
host    all          all         127.0.0.1/32     trust          # the health check, inside the container
host    all          itfactory     $NET  scram-sha-256  # IT Factory, on its own Docker network
hostssl replication  replicator  $B/32  scram-sha-256  # server B, for replication only, over TLS
EOF
  chown 999:999 "$DIR/server.key" "$DIR/server.crt" "$DIR/pg_hba.conf"   # 999: the postgres user of the image
  chmod 600 "$DIR/server.key" "$DIR/pg_hba.conf"
  chmod 644 "$DIR/server.crt"

  PW=$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c 32)
  sql -v pw="$PW" -v slot="$SLOT" > /dev/null <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'replicator') THEN CREATE ROLE replicator WITH REPLICATION LOGIN; END IF;
END $$;
ALTER ROLE replicator WITH REPLICATION LOGIN PASSWORD :'pw';
SELECT pg_create_physical_replication_slot(:'slot') WHERE NOT EXISTS (SELECT FROM pg_replication_slots WHERE slot_name = :'slot');
SQL

  cat > "$OVR" <<EOF
# Written by scripts/replica.sh primary: the database of server A sends its changes to server B ($B), over TLS.
# Listed in COMPOSE_FILE in .env. To stop: sudo bash scripts/replica.sh off
services:
  db:
    command: ["postgres", "-c", "wal_level=replica", "-c", "max_wal_senders=5", "-c", "max_replication_slots=5",
              "-c", "max_slot_wal_keep_size=10GB",  # server B away for long: A keeps at most 10 GB for it, then B is copied again
              "-c", "ssl=on", "-c", "ssl_cert_file=/etc/it-factory-replication/server.crt", "-c", "ssl_key_file=/etc/it-factory-replication/server.key",
              "-c", "hba_file=/etc/it-factory-replication/pg_hba.conf"]
    volumes:
      - $DIR:/etc/it-factory-replication:ro,z
    ports:
      - "$A:5432:5432"   # this address only; pg_hba.conf lets server B in for replication, and nobody else
    networks: [database, replication]
networks:
  replication: {}
EOF
  add_file "$OVR"
  echo primary > "$DIR/role"
  echo "$B" > "$DIR/peer"
  docker compose up -d db
  wait_db
  docker compose up -d --force-recreate app
  if [ -n "${REPLICA_PWFILE:-}" ]; then   # 2.3b: for ha.sh, which gives it to server B on standard input, never on a screen
    (umask 077; printf '%s\n' "$PW" > "$REPLICA_PWFILE")
    echo "This server sends its changes to $B, over TLS."
    return 0
  fi
  cat <<EOF

Server A is ready. Now on server B, with the same version of IT Factory in $PWD, setup.sh done,
and the master key of this server in /etc/it-factory/master.key (DEPLOYMENT.md, Migration 2, step 2):

1. Paste this, as it is: the certificate of server A, that server B checks.

sudo install -d -m 755 $DIR && sudo tee $DIR/primary.crt > /dev/null <<'CRT'
$(cat "$DIR/server.crt")
CRT

2. Then run:  sudo bash scripts/replica.sh standby
   It asks for this address:                       $A
   the replication password, shown only now:       $PW
   and the database password of server A:          $(get DB_PASSWORD)
   (the copy holds the database of A with its own password: IT Factory on B needs it after a failover)
EOF
}

standby() {
  builtin || die "Server B uses the built-in database too: COMPOSE_PROFILES=builtin-db in .env."
  [ -s "$DIR/primary.crt" ] || die "First paste the certificate printed by 'replica.sh primary' on server A."
  [ -s /etc/it-factory/master.key ] || die "Put the master key of server A in /etc/it-factory/master.key first: after a failover, it opens the data."
  [ "$(role)" = primary ] && die "This server is server A. Run this on server B."
  A=${REPLICA_A:-}
  [ -n "$A" ] || read -rp "Address of server A: " A
  ip_ok "$A" || die "$A is not an IP address."
  PW=${REPLICA_PW:-}
  if [ -z "$PW" ]; then read -rsp "Replication password printed on server A: " PW; echo; fi
  [ -n "$PW" ] || die "No password given."
  DBPW=${REPLICA_DBPW:-}
  if [ -z "$DBPW" ]; then read -rsp "Database password of server A, printed with it: " DBPW; echo; fi
  [[ "$DBPW" =~ ^[A-Za-z0-9]{16,}$ ]] || die "This is not the database password printed on server A."
  OK=${REPLICA_YES:-}
  [ -n "$OK" ] || read -rp "This replaces the database of this server with a live copy of server A. Type yes: " OK
  [ "$OK" = yes ] || { echo "Nothing was changed."; exit 1; }

  cat > "$OVR" <<EOF
# Written by scripts/replica.sh standby: the database of server B follows server A ($A), read-only.
# IT Factory (app) stays stopped until a failover: sudo bash scripts/standby.sh failover
services:
  app:
    profiles: [promoted]
$(for a in flows ztf; do [[ ",$(get COMPOSE_PROFILES)," == *",$a,"* ]] && printf '  %s:\n    profiles: [promoted]   # 2.3b: its add-ons wait too, ready\n' "$a"; done)
  db:
    command: ["postgres", "-c", "hot_standby=on", "-c", "wal_level=replica", "-c", "max_wal_senders=5", "-c", "max_replication_slots=5"]
    volumes:
      - $DIR:/etc/it-factory-replication:ro,z
    networks: [database, replication]   # replication: the way out to server A
networks:
  replication: {}
EOF
  chmod 644 "$DIR/primary.crt"
  add_file "$OVR"
  docker compose stop app >/dev/null 2>&1 || true
  docker compose rm -sf db
  docker volume rm -f it-factory_db18 >/dev/null
  docker compose up --no-start db      # an empty volume, made by Compose, for the copy
  echo "Copying the database of server A..."
  docker run --rm -v it-factory_db18:/var/lib/postgresql --entrypoint bash "$IMAGE" -c 'mkdir -p "$1" && chown postgres:postgres "$1" && chmod 700 "$1"' _ "$PGDATA_IN"
  docker run --rm --user postgres --network host -v it-factory_db18:/var/lib/postgresql -v "$DIR:/etc/it-factory-replication:ro,z" -e PGPASSWORD="$PW" \
    --entrypoint pg_basebackup "$IMAGE" -D "$PGDATA_IN" -X stream -R -S "$SLOT" -c fast -P \
    -d "host=$A port=5432 user=replicator sslmode=verify-full sslrootcert=/etc/it-factory-replication/primary.crt application_name=$SLOT"
  set_env DB_PASSWORD "$DBPW"   # the copy is A's database, with A's password for the it-factory user
  echo standby > "$DIR/role"
  echo "$A" > "$DIR/peer"
  docker compose up -d db
  wait_db
  for _ in $(seq 1 15); do
    [ "$(sql -c 'SELECT status FROM pg_stat_wal_receiver' 2>/dev/null)" = streaming ] && { echo "Server B follows server A. IT Factory stays stopped here until: sudo bash scripts/standby.sh failover"; return 0; }
    sleep 2
  done
  die "The copy is made, but server B does not receive the changes yet: sudo bash scripts/replica.sh status, and sudo docker compose logs --tail 30 db"
}

status() {
  case "$(role)" in
    primary)
      echo "This server is server A (primary). Server B: $(cat "$DIR/peer" 2>/dev/null)"
      sql -c "SELECT 'replica '||coalesce(host(client_addr),'?')||': '||state||', '||sync_state||', behind by '||pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn))||coalesce(', '||round(extract(epoch FROM replay_lag)::numeric,1)||' s','') FROM pg_stat_replication" \
        | sed 's/^/  /' | grep . || echo "  No replica is connected now."
      sql -c "SELECT '  slot '||slot_name||': '||CASE WHEN active THEN 'in use' ELSE 'waiting for server B' END||', '||coalesce(wal_status,'') FROM pg_replication_slots";;
    standby)
      echo "This server is server B (standby of $(cat "$DIR/peer" 2>/dev/null))."
      sql -c "SELECT '  receiving: '||status||', last change '||coalesce(to_char(latest_end_time,'YYYY-MM-DD HH24:MI:SS'),'?') FROM pg_stat_wal_receiver" | grep . || echo "  Not receiving now."
      sql -c "SELECT '  behind: '||coalesce(round(extract(epoch FROM now()-pg_last_xact_replay_timestamp())::numeric,1)::text||' s since the last change applied','nothing applied yet')";;
    promoted) echo "This server was server B and is now the one in use (promoted).";;
    *) echo "No streaming replication on this server.";;
  esac
}

off() {
  [ "$(role)" = primary ] || die "Run it on server A."
  OK=${REPLICA_YES:-}
  [ -n "$OK" ] || read -rp "Stop sending changes to server B? Type yes: " OK
  [ "$OK" = yes ] || exit 1
  sql -v slot="$SLOT" -c "SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = :'slot' AND NOT active" >/dev/null || true
  drop_file "$OVR"
  rm -f "$OVR" "$DIR/role"
  docker compose up -d --force-recreate db
  wait_db
  docker compose up -d --force-recreate app
  echo "Replication stopped. The database of server A is again on its internal network only. Server B keeps its last copy."
}

grant() {
  if builtin; then
    sql -c "GRANT pg_monitor TO itfactory" && echo "IT Factory can read the replication status."
  else
    echo "On your PostgreSQL, as a superuser:  GRANT pg_monitor TO itfactory;"
  fi
}

case "${1:-}" in
  primary) primary;; standby) standby;; status) status;; off) off;; grant) grant;;
  *) sed -n '2,11p' "$0"; exit 1;;
esac
