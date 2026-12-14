#!/usr/bin/env bash
# Checks a running Adminbox, without changing anything.
#   sudo bash scripts/check.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
BAD=0
say() { if [ "$2" = ok ]; then echo "OK      $1"; else echo "PROBLEM $1${3:+: $3}"; BAD=1; fi; }
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }
HOST=$(get ADMINBOX_HOST); HTTP=$(get HTTP_PORT); HTTPS=$(get HTTPS_PORT); HTTP=${HTTP:-80}; HTTPS=${HTTPS:-443}
KEY=/etc/adminbox/master.key
CURL=(curl -s --noproxy '*' -m 10 --resolve "$HOST:$HTTPS:127.0.0.1" --resolve "$HOST:$HTTP:127.0.0.1")

[ -s "$KEY" ] && say "master key exists" ok || say "master key exists" no "$KEY"
[ "$(stat -c '%a %u' "$KEY" 2>/dev/null)" = "400 10001" ] && say "only Adminbox and root can read the master key" ok || say "only Adminbox and root can read the master key" no "$(stat -c 'mode %a, owner %u' "$KEY" 2>/dev/null)"
[ "$(stat -c %a .env 2>/dev/null)" = 600 ] && say "only root can read .env" ok || say "only root can read .env" no
# 2.0: a standby server B (streaming or from backups) keeps Adminbox stopped until a failover; server A publishes its
# database to server B only. See DEPLOYMENT.md, Part 5.
REPL=$(cat /etc/adminbox/replication/role 2>/dev/null); STANDBY=$(grep -E '^ROLE=' /etc/adminbox/standby.conf 2>/dev/null | cut -d= -f2)
if [ "$REPL" = standby ] || [ "$STANDBY" = receiver ]; then
  echo "INFO    this is a standby server: Adminbox stays stopped here until sudo bash scripts/standby.sh failover"
  H=$(docker compose ps --format '{{.Health}}' db 2>/dev/null); [ "$H" = healthy ] && say "container db is healthy" ok || say "container db is healthy" no "${H:-not running}"
  if [ "$REPL" = standby ]; then
    R=$(docker compose exec -T db psql -U adminbox -d adminbox -Atc "SELECT status FROM pg_stat_wal_receiver" 2>/dev/null)
    [ "$R" = streaming ] && say "this server receives the changes of server A" ok || say "this server receives the changes of server A" no "${R:-not receiving}. See: sudo bash scripts/replica.sh status"
  fi
  if [ "$STANDBY" = receiver ]; then
    N=$(find /var/lib/adminbox-standby/copies -maxdepth 1 -name 'adminbox-*.dump' -mmin -1500 2>/dev/null | wc -l)
    [ "$N" -gt 0 ] && say "a copy of server A came in the last 25 hours" ok || say "a copy of server A came in the last 25 hours" no "none. On server A: sudo bash scripts/standby.sh status"
  fi
  [ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above."
  exit "$BAD"
fi
for S in $(docker compose ps --services 2>/dev/null); do
  H=$(docker compose ps --format '{{.Health}}' "$S" 2>/dev/null)
  [ "$H" = healthy ] && say "container $S is healthy" ok || say "container $S is healthy" no "${H:-not running}"
done
R=$("${CURL[@]}" -k "https://$HOST:$HTTPS/health"); [[ "$R" == *'"ok"'* ]] && say "HTTPS answers, and the database works ($R)" ok || say "HTTPS answers, and the database works" no "$R"
R=$("${CURL[@]}" -o /dev/null -w '%{http_code} %{redirect_url}' "http://$HOST:$HTTP/"); [[ "$R" == "308 https://"* ]] && say "HTTP is sent to HTTPS" ok || say "HTTP is sent to HTTPS" no "$R (normal if you chose HTTP in General settings)"
R=$("${CURL[@]}" -k -o /dev/null -w '%{http_code}' "https://$HOST:$HTTPS/api/state"); [ "$R" = 401 ] && say "nothing is shown without signing in" ok || say "nothing is shown without signing in" no "$R"
R=$(echo | openssl s_client -connect "127.0.0.1:$HTTPS" -servername "$HOST" 2>/dev/null | openssl x509 -noout -enddate -checkend 1209600 2>/dev/null); [[ "$R" == *"will not expire"* ]] && say "the certificate is valid for more than 14 days" ok || say "the certificate is valid for more than 14 days" no "$R"
DBC=$(docker compose ps -q db 2>/dev/null)
if [ "$REPL" = primary ] && [ -n "$DBC" ]; then
  PEER=$(cat /etc/adminbox/replication/peer 2>/dev/null)
  echo "INFO    the database sends its changes to server B ($PEER): it is published for replication only, over TLS"
  R=$(docker compose exec -T db psql -U adminbox -d adminbox -Atc "SELECT count(*) FROM pg_stat_replication WHERE state = 'streaming'" 2>/dev/null)
  [ "${R:-0}" -gt 0 ] && say "server B receives the changes" ok || say "server B receives the changes" no "no replica connected. See: sudo bash scripts/replica.sh status"
  R=$(grep -cvE '^\s*(#|$)|^(local|host\s+all\s+all\s+127\.0\.0\.1/32\s+trust)|^host\s+all\s+adminbox\s|^hostssl\s+replication\s+replicator\s' /etc/adminbox/replication/pg_hba.conf 2>/dev/null)
  [ "$R" = 0 ] && say "only Adminbox and server B may connect to the database" ok || say "only Adminbox and server B may connect to the database" no "check /etc/adminbox/replication/pg_hba.conf"
  DBC=""   # the checks of an internal-only database do not apply here
else
  R=$(docker compose port db 5432 2>/dev/null); [ -z "$R" ] || [ "$R" = ":0" ] && say "the database is not reachable from the network" ok || say "the database is not reachable from the network" no "$R"
fi
if [ -n "$DBC" ] && [ "$REPL" != promoted ]; then
  # The database must be only on internal networks, alone with Adminbox, and unable to connect to anything, even this server.
  NETS=$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$DBC" 2>/dev/null)
  APPC=$(docker compose ps -q app 2>/dev/null); R=""; OTHERS=""; TARGETS=$(hostname -I 2>/dev/null | awk '{print $1}')
  for N in $NETS; do
    [ "$(docker network inspect -f '{{.Internal}}' "$N" 2>/dev/null)" = true ] || R="$R $N"
    for C in $(docker network inspect -f '{{range $id, $c := .Containers}}{{$id}} {{end}}' "$N" 2>/dev/null); do
      [[ "$DBC" == "$C"* || "$C" == "$DBC"* || ( -n "$APPC" && ( "$APPC" == "$C"* || "$C" == "$APPC"* ) ) ]] || OTHERS="$OTHERS $(docker inspect -f '{{.Name}}' "$C" 2>/dev/null)"
    done
    TARGETS="$TARGETS $(docker network inspect -f '{{range .IPAM.Config}}{{.Gateway}} {{end}}' "$N" 2>/dev/null | grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}')"
  done
  [ -n "$NETS" ] && [ -z "$R" ] && say "the database is only on an internal network ($NETS)" ok || say "the database is only on an internal network" no "not internal:${R:- none found}. Run: sudo docker compose up -d"
  [ -z "$OTHERS" ] && say "only Adminbox is on the database's network" ok || say "only Adminbox is on the database's network" no "also:$OTHERS"
  REACHED=""
  for T in $TARGETS; do for P in 22 "$HTTPS"; do  # SSH and HTTPS listen on every address of the server
    docker compose exec -T db timeout 3 bash -c "</dev/tcp/$T/$P" >/dev/null 2>&1 && REACHED="$REACHED $T:$P"
  done; done
  [ -z "$REACHED" ] && say "the database cannot connect out, not even to this server" ok || say "the database cannot connect out, not even to this server" no "it reached$REACHED. Update Docker, then: sudo docker compose down && sudo docker compose up -d"
fi
R=$(docker compose exec -T app id -u 2>/dev/null); [ "$R" = 10001 ] && say "Adminbox does not run as root" ok || say "Adminbox does not run as root" no "user ${R:-unknown}"
if command -v getenforce >/dev/null; then
  R=$(getenforce 2>/dev/null); [ "$R" = Enforcing ] && say "SELinux is on" ok || say "SELinux is on" no "$R"
  R=$(docker compose exec -T app cat /proc/1/attr/current 2>/dev/null | tr -d '\0'); [[ "$R" == *:container_t:* ]] && say "SELinux protects Adminbox" ok || say "SELinux protects Adminbox" no "${R:-unknown}. See step 1.2 of DEPLOYMENT.md"
fi
# The updater is optional: without it, updates are installed with git pull (DEPLOYMENT.md, Part 3).
if systemctl is-enabled adminbox-updater.path >/dev/null 2>&1; then
  [ -f /var/lib/adminbox-updates/updater.json ] && [ -s /etc/adminbox/update-signers ] && say "the updater is ready" ok || say "the updater is ready" no "run: sudo bash scripts/install-updater.sh"
  R=$(stat -c %u /etc/adminbox/update-signers 2>/dev/null); [ "$R" = 0 ] && say "only root can change the update signers" ok || say "only root can change the update signers" no "owner ${R:-none}"
else
  echo "INFO    the updater is not installed: updates are installed with git pull (see DEPLOYMENT.md, Part 3)"
fi
[ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above, then at: sudo docker compose logs --tail 50 app"
exit "$BAD"
