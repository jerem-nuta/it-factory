#!/usr/bin/env bash
# Checks a running IT Factory, without changing anything.
#   sudo bash scripts/check.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
BAD=0
say() { if [ "$2" = ok ]; then echo "OK      $1"; else echo "PROBLEM $1${3:+: $3}"; BAD=1; fi; }
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }
HOST=$(get ITFACTORY_HOST); HTTP=$(get HTTP_PORT); HTTPS=$(get HTTPS_PORT); HTTP=${HTTP:-80}; HTTPS=${HTTPS:-443}
KEY=/etc/it-factory/master.key
CURL=(curl -s --noproxy '*' -m 10 --resolve "$HOST:$HTTPS:127.0.0.1" --resolve "$HOST:$HTTP:127.0.0.1")
# 2.5c: the version first (Jerem, 18 December 17:25: "still 2.4e"): the code of this folder, then what the app runs
CODE=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' itfactory/__init__.py 2>/dev/null); TAG=$(git describe --tags 2>/dev/null)
echo "INFO    IT Factory ${CODE:-?}${TAG:+ ($TAG)} on $(hostname -s)"

# 2.5g: the clock (Jerem, 19 December 09:56: a phone code accepted only after several tries). Phone codes follow it, to about 30 seconds
clock() {
  local sync off
  command -v timedatectl > /dev/null 2>&1 || return 0
  if systemd-detect-virt -cq 2> /dev/null; then  # a container: its clock is the one of its host, which keeps it right
    say "the clock is the one of the host (this server is a container)" ok
    return 0
  fi
  sync=$(timedatectl show -p NTPSynchronized --value 2> /dev/null)
  off=$(chronyc -n tracking 2> /dev/null | awk '/^System time/ {print ($4 < 0 ? -$4 : $4)}')
  if [ "$sync" != yes ]; then
    say "the clock is set by a time server" no "it is not, and phone codes need the right time: chronyc sources shows the time servers it tries (DEPLOYMENT.md, step 1)"
  elif [ -n "$off" ] && awk -v o="$off" 'BEGIN { exit !(o > 5) }'; then
    say "the clock is within 5 seconds of its time server" no "$off seconds: sudo chronyc makestep"
  else
    say "the clock is set by a time server${off:+ (${off} s from it)}" ok
  fi
}
clock

VKEY=/etc/it-factory/vault/vault.key
if [ "$(get ITFACTORY_READONLY)" = 1 ]; then
  # 2.4b: a read-only server, layer 1 of the protection of its passwords: no key on its disk, no swap, no core dump
  echo "INFO    this is the read-only server $(get READONLY_NAME): its keys come from the primary, or from two key shares, into memory only"
  { [ ! -e "$KEY" ] && [ ! -e "$VKEY" ]; } && say "no key file on this server" ok || say "no key file on this server" no "remove $KEY and $VKEY: a read-only server never keeps a key"
  [ -z "$(swapon --show --noheadings 2>/dev/null)" ] && say "no swap: a key in memory never reaches a disk" ok || say "no swap: a key in memory never reaches a disk" no "sudo swapoff -a, and comment the swap line of /etc/fstab"
  [ "$(sysctl -n kernel.core_pattern 2>/dev/null)" = "|/bin/false" ] && [ "$(sysctl -n fs.suid_dumpable 2>/dev/null)" = 0 ] && say "core dumps off" ok || say "core dumps off" no "/etc/sysctl.d/90-it-factory-ro.conf: kernel.core_pattern=|/bin/false and fs.suid_dumpable=0, then sudo sysctl --system"
  R=$(cat /etc/it-factory/replication/role 2>/dev/null)
  D=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT status FROM pg_stat_wal_receiver" 2>/dev/null)
  [ "$D" = streaming ] && say "its copy of the database follows the primary" ok || say "its copy of the database follows the primary" no "${D:-not receiving} (role ${R:-none}). See: sudo bash scripts/replica.sh status"
  for S in app db localdb keeper; do
    H=$(docker compose ps --format '{{.State}} {{.Health}}' "$S" 2>/dev/null)
    [[ "$H" == running* && "$H" != *unhealthy* ]] && say "container $S runs" ok || say "container $S runs" no "${H:-not running}"
  done
  R=$("${CURL[@]}" -k "https://$HOST:$HTTPS/health"); [[ "$R" == *'"readonly": true'* || "$R" == *'"readonly":true'* ]] && say "HTTPS answers ($R)" ok || say "HTTPS answers" no "$R"
  [ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above."
  exit "$BAD"
fi
[ -s "$KEY" ] && say "master key exists" ok || say "master key exists" no "$KEY"
[ "$(stat -c '%a %u' "$KEY" 2>/dev/null)" = "400 10001" ] && say "only IT Factory and root can read the master key" ok || say "only IT Factory and root can read the master key" no "$(stat -c 'mode %a, owner %u' "$KEY" 2>/dev/null)"
# 2.4b: the vault key, once made (scripts/vault-key.sh); Maintenance, Keys says whether the vault uses it
if [ -e "$VKEY" ]; then
  [ "$(stat -c '%a %u' "$VKEY" 2>/dev/null)" = "400 10001" ] && say "only IT Factory and root can read the vault key" ok || say "only IT Factory and root can read the vault key" no "$(stat -c 'mode %a, owner %u' "$VKEY" 2>/dev/null)"
else
  echo "INFO    no vault key on this server: sudo bash scripts/vault-key.sh, before Maintenance, Keys, Give the vault its own key"
fi
[ "$(stat -c %a .env 2>/dev/null)" = 600 ] && say "only root can read .env" ok || say "only root can read .env" no
# 2.0: a standby server B (streaming or from backups) keeps IT Factory stopped until a failover; server A publishes its
# database to server B only. See DEPLOYMENT.md, Part 5.
REPL=$(cat /etc/it-factory/replication/role 2>/dev/null); STANDBY=$(grep -E '^ROLE=' /etc/it-factory/standby.conf 2>/dev/null | cut -d= -f2)
if [ "$REPL" = standby ] || [ "$STANDBY" = receiver ]; then
  echo "INFO    this is a standby server: IT Factory stays stopped here until sudo bash scripts/standby.sh failover"
  if [[ ",$(get COMPOSE_PROFILES)," != *,ha3,* ]]; then H=$(docker compose ps --format '{{.Health}}' db 2>/dev/null); [ "$H" = healthy ] && say "container db is healthy" ok || say "container db is healthy" no "${H:-not running}"; fi
  if [ "$REPL" = standby ]; then
    R=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT status FROM pg_stat_wal_receiver" 2>/dev/null)
    [ "$R" = streaming ] && say "this server receives the changes of server A" ok || say "this server receives the changes of server A" no "${R:-not receiving}. See: sudo bash scripts/replica.sh status"
  fi
  if [ "$STANDBY" = receiver ]; then
    N=$(find /var/lib/it-factory-standby/copies -maxdepth 1 -name 'it-factory-*.dump' -mmin -1500 2>/dev/null | wc -l)
    [ "$N" -gt 0 ] && say "a copy of server A came in the last 25 hours" ok || say "a copy of server A came in the last 25 hours" no "none. On server A: sudo bash scripts/standby.sh status"
  fi
  [ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above."
  exit "$BAD"
fi
# 2.5f: with two servers, the other one took the work of this one (itfactory/aside.py): nothing runs here, on purpose
R=$("${CURL[@]}" "http://127.0.0.1:$HTTP/health")
if [[ "$R" == *'"stepped aside"'* ]]; then
  R=$(sed -n 's/.*"work": *"\([^"]*\)".*/\1/p' <<< "$R")
  echo "INFO    this server stepped aside: ${R:-the other server} has the work of IT Factory now, so nothing runs here and nothing can be changed"
  echo "INFO    to make it follow: Maintenance, Deployment and recovery, Bring it back. Only if ${R:-the other server} is lost for good: sudo docker compose exec app python -m itfactory take-work"
  [ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above."
  exit "$BAD"
fi
for S in $(docker compose ps --services 2>/dev/null); do
  for _ in $(seq 1 20); do H=$(docker compose ps --format '{{.Health}}' "$S" 2>/dev/null); [ "$H" = starting ] || break; sleep 2; done   # 2.5f: just started: Docker's first check says it
  [ "$H" = healthy ] && say "container $S is healthy" ok || say "container $S is healthy" no "${H:-not running}"
done
R=$("${CURL[@]}" -k "https://$HOST:$HTTPS/health"); [[ "$R" == *'"ok"'* ]] && say "HTTPS answers, and the database works ($R)" ok || say "HTTPS answers, and the database works" no "$R"
RUN=$(printf '%s' "$R" | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p')
if [ -n "$RUN" ]; then [ "$RUN" = "$CODE" ] && say "the app runs the version of this folder ($RUN)" ok || say "the app runs the version of this folder" no "it runs $RUN, the folder holds $CODE. Run: sudo docker compose up -d --build"; fi
R=$("${CURL[@]}" -o /dev/null -w '%{http_code} %{redirect_url}' "http://$HOST:$HTTP/"); [[ "$R" == "308 https://"* ]] && say "HTTP is sent to HTTPS" ok || say "HTTP is sent to HTTPS" no "$R (normal if you chose HTTP in General settings)"
R=$("${CURL[@]}" -k -o /dev/null -w '%{http_code}' "https://$HOST:$HTTPS/api/state"); [ "$R" = 401 ] && say "nothing is shown without signing in" ok || say "nothing is shown without signing in" no "$R"
R=$(echo | openssl s_client -connect "127.0.0.1:$HTTPS" -servername "$HOST" 2>/dev/null | openssl x509 -noout -enddate -checkend 1209600 2>/dev/null); [[ "$R" == *"will not expire"* ]] && say "the certificate is valid for more than 14 days" ok || say "the certificate is valid for more than 14 days" no "$R"
DBC=$(docker compose ps -q db 2>/dev/null)
if [ "$REPL" = primary ] && [ -n "$DBC" ]; then
  PEER=$(cat /etc/it-factory/replication/peer 2>/dev/null); ROS=$(awk '{print $1}' /etc/it-factory/replication/readonly 2>/dev/null | paste -sd' ')
  echo "INFO    the database sends its changes to ${PEER:+server B ($PEER)}${PEER:+${ROS:+ and to }}${ROS:+the read-only server $ROS}: it is published for replication only, over TLS"
  follows() { [ "$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT count(*) > 0 FROM pg_stat_replication WHERE state = 'streaming' AND $1" 2>/dev/null)" = t ]; }
  if [ -n "$PEER" ]; then follows "client_addr = '$PEER'" && say "server B receives the changes" ok || say "server B receives the changes" no "it is not connected. See: sudo bash scripts/replica.sh status"; fi
  for N in $ROS; do   # 2.5e: each read-only server by its name
    follows "usename = 'ro_${N//-/_}'" && say "the read-only server $N receives the changes" ok || say "the read-only server $N receives the changes" no "it is not connected. On it: cd /opt/it-factory && sudo bash scripts/check.sh"
  done
  R=$(grep -cvE '^\s*(#|$)|^(local|host\s+all\s+all\s+127\.0\.0\.1/32\s+trust)|^host\s+all\s+itfactory\s|^hostssl\s+replication\s+(replicator|ro_[a-z0-9_]+)\s' /etc/it-factory/replication/pg_hba.conf 2>/dev/null)
  [ "$R" = 0 ] && say "only IT Factory and its other servers may connect to the database" ok || say "only IT Factory and its other servers may connect to the database" no "check /etc/it-factory/replication/pg_hba.conf"
  DBC=""   # the checks of an internal-only database do not apply here
elif [[ ",$(get COMPOSE_PROFILES)," != *,ha3,* ]]; then   # three servers: see their own checks below
  R=$(docker compose port db 5432 2>/dev/null); [ -z "$R" ] || [ "$R" = ":0" ] && say "the database is not reachable from the network" ok || say "the database is not reachable from the network" no "$R"
fi
if [ -n "$DBC" ] && [ "$REPL" != promoted ]; then
  # The database must be only on internal networks, with IT Factory alone (2.2: and its flow receiver, the same image), and unable to connect to anything, even this server.
  NETS=$(docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}' "$DBC" 2>/dev/null)
  APPC=$(docker compose ps -q app 2>/dev/null); FLC=$(docker compose ps -q flows 2>/dev/null); BKC=$(docker compose ps -q bucket 2>/dev/null); R=""; OTHERS=""; TARGETS=$(hostname -I 2>/dev/null | awk '{print $1}')
  for N in $NETS; do
    [ "$(docker network inspect -f '{{.Internal}}' "$N" 2>/dev/null)" = true ] || R="$R $N"
    for C in $(docker network inspect -f '{{range $id, $c := .Containers}}{{$id}} {{end}}' "$N" 2>/dev/null); do
      [[ "$DBC" == "$C"* || "$C" == "$DBC"* || ( -n "$APPC" && ( "$APPC" == "$C"* || "$C" == "$APPC"* ) ) || ( -n "$FLC" && ( "$FLC" == "$C"* || "$C" == "$FLC"* ) ) || ( -n "$BKC" && ( "$BKC" == "$C"* || "$C" == "$BKC"* ) ) ]] || OTHERS="$OTHERS $(docker inspect -f '{{.Name}}' "$C" 2>/dev/null)"
    done
    TARGETS="$TARGETS $(docker network inspect -f '{{range .IPAM.Config}}{{.Gateway}} {{end}}' "$N" 2>/dev/null | grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}')"
  done
  [ -n "$NETS" ] && [ -z "$R" ] && say "the database is only on an internal network ($NETS)" ok || say "the database is only on an internal network" no "not internal:${R:- none found}. Run: sudo docker compose up -d"
  [ -z "$OTHERS" ] && say "only IT Factory is on the database's network" ok || say "only IT Factory is on the database's network" no "also:$OTHERS"
  REACHED=""
  for T in $TARGETS; do for P in 22 "$HTTPS"; do  # SSH and HTTPS listen on every address of the server
    docker compose exec -T db timeout 3 bash -c "</dev/tcp/$T/$P" >/dev/null 2>&1 && REACHED="$REACHED $T:$P"
  done; done
  [ -z "$BKC" ] || echo "INFO    the database has one way out, through a relay: to the bucket of Restore to any minute ($(sed -n 's/^ENDPOINT=//p' /etc/it-factory/pitr-repo.env 2>/dev/null))"
  [ -z "$REACHED" ] && say "the database cannot connect out, not even to this server" ok || say "the database cannot connect out, not even to this server" no "it reached$REACHED. Update Docker, then: sudo docker compose down && sudo docker compose up -d"
fi
R=$(docker compose exec -T app id -u 2>/dev/null); [ "$R" = 10001 ] && say "IT Factory does not run as root" ok || say "IT Factory does not run as root" no "user ${R:-unknown}"
if command -v getenforce >/dev/null; then
  R=$(getenforce 2>/dev/null); [ "$R" = Enforcing ] && say "SELinux is on" ok || say "SELinux is on" no "$R"
  R=$(docker compose exec -T app cat /proc/1/attr/current 2>/dev/null | tr -d '\0'); [[ "$R" == *:container_t:* ]] && say "SELinux protects IT Factory" ok || say "SELinux protects IT Factory" no "${R:-unknown}. See step 1.2 of DEPLOYMENT.md"
fi
# 2.2: the add-ons, when their profile is on.
PROF=$(grep -E '^COMPOSE_PROFILES=' .env 2>/dev/null | cut -d= -f2-)
if [[ ",$PROF," == *",flows,"* ]]; then
  R=$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q flows 2>/dev/null)" 2>/dev/null)
  [ "$R" = healthy ] && say "Flow logs: the receiver counts" ok || say "Flow logs: the receiver counts" no "${R:-not running}. See: sudo docker compose logs --tail 50 flows"
  R=$(docker compose exec -T app python -m itfactory flows-settings 2>/dev/null | head -1)
  [[ "$R" == *"read from: nobody yet"* || -z "$R" ]] && say "Flow logs: the Prism Centrals to read are set" no "sudo docker compose exec app python -m itfactory flows-settings --allow 10.68.40.53" || say "Flow logs: the Prism Centrals to read are set" ok
fi
if [[ ",$PROF," == *",ztf,"* ]]; then
  ZC=$(docker compose ps -q ztf 2>/dev/null)
  R=$(docker inspect -f '{{.State.Health.Status}}' "$ZC" 2>/dev/null)
  [ "$R" = healthy ] && say "ZTF: the job server answers" ok || say "ZTF: the job server answers" no "${R:-not running}. See: sudo docker compose logs --tail 50 ztf"
  R=$(docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' "$ZC" 2>/dev/null)
  [[ -n "$ZC" && "$R" != *docker.sock* ]] && say "ZTF has no access to Docker" ok || say "ZTF has no access to Docker" no "${R:-not running}"
  R=$(docker port "$ZC" 2>/dev/null)
  [[ -n "$ZC" && -z "$R" ]] && say "ZTF publishes no port" ok || say "ZTF publishes no port" no "${R:-not running}"
  R=$(stat -c %a /etc/it-factory/addons/ztf.token 2>/dev/null)
  [[ "$R" == 440 || "$R" == 444 ]] && say "the ZTF token is read only" ok || say "the ZTF token is read only" no "${R:-missing}: run sudo bash scripts/setup-ztf.sh"
fi
# 2.3: several IT Factory servers on one database (DEPLOYMENT.md, Part 5).
if [ -n "$(docker compose ps -q app 2>/dev/null)" ]; then
  while IFS=$'\t' read -r ST WHAT WHY; do
    case "$ST" in ok) say "$WHAT" ok;; no) say "$WHAT" no "$WHY";; info) echo "INFO    $WHAT${WHY:+: $WHY}";; esac
  done < <(docker compose exec -T app python -m itfactory ha-status 2>/dev/null)
  R=$(docker compose exec -T app python -c "import urllib.request,json;print(json.load(urllib.request.urlopen('http://127.0.0.1:8080/health'))['status'])" 2>/dev/null)
  [ "$R" = ok ] && say "/health says ok (what Keepalived and HAProxy ask)" ok || say "/health says ok (what Keepalived and HAProxy ask)" no "${R:-no answer}"
fi
# 2.3b: three servers, each with PostgreSQL under Patroni and a member of etcd (DEPLOYMENT.md, Part 5)
if [[ ",$PROF," == *",ha3,"* ]]; then
  N=$(python3 -c 'import json; print(len(json.load(open("/etc/it-factory/ha.json"))["servers"]))' 2>/dev/null || echo 0)
  PL=$(docker compose --profile ha3 exec -T pg patronictl list -f json 2>/dev/null)
  while IFS=$'\t' read -r ST WHAT WHY; do
    case "$ST" in ok) say "$WHAT" ok;; no) say "$WHAT" no "$WHY";; esac
  done < <(PL="$PL" python3 - "$N" << 'PY'
import json, os, sys
n = int(sys.argv[1])
try:
    ms = json.loads(os.environ.get("PL") or "[]")
except ValueError:
    ms = []
see = "sudo docker compose --profile ha3 exec pg patronictl list"
lead = [m["Member"] for m in ms if m.get("Role") == "Leader" and m.get("State") == "running"]
streaming = [m["Member"] for m in ms if m.get("State") == "streaming"]
sync = [m["Member"] for m in ms if m.get("Role") == "Sync Standby"]
def line(good, what, why):
    print("ok" if good else "no", what, why, sep="\t")
line(lead, f"Patroni: PostgreSQL takes changes on {lead[0] if lead else 'no server'}", f"no leader. See: {see}")
line(n > 1 and len(streaming) >= n - 1, f"Patroni: the other servers copy every change ({len(streaming)} of {max(n - 1, 0)})", f"See: {see}")
line(sync, f"Patroni: {sync[0] if sync else 'no server'} is the synchronous standby, with every change", "none: a failover now could lose the last changes")
PY
)
  R=$(docker compose --profile ha3 exec -T etcd etcdctl endpoint health --cluster 2>&1 | grep -c ' is healthy')
  [ "$N" -gt 0 ] && [ "${R:-0}" -ge "$N" ] && say "etcd: every member answers ($R of $N)" ok || say "etcd: every member answers (${R:-0} of $N)" no "etcd goes on while most members answer. See: sudo docker compose --profile ha3 exec etcd etcdctl endpoint health --cluster"
  R=$(get DATABASE_URL | grep -o 'host=[0-9.]*' | sort | tr '\n' ' ')
  WANT=$(python3 -c 'import json; print(" ".join(sorted("host=" + s["ip"] for s in json.load(open("/etc/it-factory/ha.json"))["servers"])))' 2>/dev/null)
  [ -n "$WANT" ] && [ "${R% }" = "$WANT" ] && say "IT Factory here tries every server for its database" ok || say "IT Factory here tries every server for its database" no "DATABASE_URL has ${R:-no server}: Deployment and recovery, Check every server"
  if systemctl is-active -q firewalld 2>/dev/null; then
    OPEN=" $(firewall-cmd --list-ports 2>/dev/null) "; R=""
    for P in 2379 2380 5432 8008; do [[ "$OPEN" == *" $P/tcp "* ]] && R="$R $P"; done
    [ -z "$R" ] && say "only the other servers reach PostgreSQL, etcd and Patroni here" ok || say "only the other servers reach PostgreSQL, etcd and Patroni here" no "open to everyone:$R. Close them: sudo firewall-cmd --permanent --remove-port=5432/tcp (and the others), then sudo firewall-cmd --reload"
  else
    say "firewalld runs" no "PostgreSQL, etcd and Patroni answer every address that reaches this server (they still ask for TLS and passwords). Turn it on: sudo systemctl enable --now firewalld, then Deployment and recovery, Check every server"
  fi
fi
# 2.3: the moving address (scripts/ha.sh vip)
VIP=$(get ITFACTORY_VIP)
if [ -n "$VIP" ]; then
  systemctl is-active -q keepalived && say "Keepalived keeps the moving address $VIP" ok || say "Keepalived keeps the moving address $VIP" no "it is stopped: sudo systemctl start keepalived"
  if [ -n "$(ip -o -4 addr show to "$VIP" 2>/dev/null)" ]; then echo "INFO    this server holds the moving address $VIP"; else echo "INFO    another server holds the moving address $VIP (or none: sudo bash scripts/ha.sh status)"; fi
  R=$(getent hosts "$HOST" | awk '{print $1}' | head -1)
  [ "$R" = "$VIP" ] && say "the name $HOST points to the moving address" ok || say "the name $HOST points to the moving address" no "it gives ${R:-nothing}: point it to $VIP"
else
  echo "INFO    no moving address: people reach IT Factory at this server's own address (sudo bash scripts/ha.sh vip 10.68.40.70)"
fi
# The updater is optional: without it, updates are installed with git pull (DEPLOYMENT.md, Part 3).
if systemctl is-enabled it-factory-updater.path >/dev/null 2>&1; then
  [ -f /var/lib/it-factory-updates/updater.json ] && [ -s /etc/it-factory/update-signers ] && say "the updater is ready" ok || say "the updater is ready" no "run: sudo bash scripts/install-updater.sh"
  # 2.6j: INFO, never PROBLEM: during an update from the page, the folder already holds the next one
  cmp -s scripts/updater.py /usr/local/sbin/it-factory-updater || echo "INFO    the updater is not the one of this version: sudo bash scripts/install-updater.sh"
  R=$(stat -c %u /etc/it-factory/update-signers 2>/dev/null); [ "$R" = 0 ] && say "only root can change the update signers" ok || say "only root can change the update signers" no "owner ${R:-none}"
else
  echo "INFO    the updater is not installed: updates are installed with git pull (see DEPLOYMENT.md, Part 3)"
fi
[ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above, then at: sudo docker compose logs --tail 50 app"
exit "$BAD"
