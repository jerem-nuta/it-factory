#!/usr/bin/env bash
# 2.3: the servers of IT Factory. Run as root on an IT Factory server, in its folder.
#   sudo bash scripts/ha.sh vip 10.68.40.70     the moving address of IT Factory on this server (Keepalived), even when it is the only one
#   sudo bash scripts/ha.sh status              who holds the moving address, and what Keepalived says
#   sudo bash scripts/ha.sh vip-off             take the moving address off this server (the name must point to the server again)
#   sudo bash scripts/ha.sh servers             2.3b: the servers of IT Factory, as Deployment and recovery shows them
# 2.3b: Maintenance, Deployment and recovery runs these through the updater (scripts/updater.py, a fixed list):
#   hostkey IP, key-install, check-key, add IP NAME SITE FINGERPRINT, remove NAME, primary NAME,
#   add-two IP NAME SITE FINGERPRINT IP NAME SITE FINGERPRINT (three servers: PostgreSQL under Patroni, and etcd)
#   2.4b: readonly-add IP NAME SITE FINGERPRINT DNS yes|no, readonly-remove NAME (a read-only server: no key on its disk)
# 2.3b: scripts/logs.py --all runs logs-of IP SINCE (the zip of another server, made there by remote-logs)
# On the other servers this script is /usr/local/sbin/it-factory-ha, run through sudo with the servers' key: ops remote-* only.
# Point the DNS name of IT Factory, and the syslog of each Prism Central, to the moving address, never to a server:
# when a server is added, removed or lost, the address moves and nothing else changes.
set -euo pipefail
if [ "$(basename "$0")" = it-factory-ha ]; then cd "${ITFACTORY_APP:-/opt/it-factory}" 2>/dev/null || cd /; else cd "$(dirname "$0")/.."; fi
CONF=/etc/keepalived/keepalived.conf
CHECK=/usr/local/libexec/it-factory-vip-check
SECRET=/etc/it-factory/vip.conf          # root only: the VRRP password and the peers
die() { echo "$*" >&2; exit 1; }
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }   # empty when not set (never stops the script)
set_env() {  # KEY VALUE in .env; the value may hold & # \\ (2.3b: the address of the database, with its options)
  local v
  v=$(printf '%s' "$2" | sed 's/[&#\\]/\\&/g')
  if grep -qE "^$1=" .env; then sed -i "s#^$1=.*#$1=$v#" .env; else printf '%s=%s\n' "$1" "$2" >> .env; fi
}
unset_env() { sed -i "/^$1=/d" .env; }
held() { [ -n "$(ip -o -4 addr show to "$1" 2>/dev/null)" ]; }   # this server holds ADDRESS now
is_v4() { [[ "$1" =~ ^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})$ ]] && for o in "${BASH_REMATCH[@]:1}"; do [ "$o" -le 255 ] || return 1; done; }

# The interface, the address and the prefix that reach ADDRESS from this server: "dev src prefix".
where() {
  local dev src pfx
  dev=$(ip -4 route get "$1" 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')
  src=$(ip -4 route get "$1" 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
  # 2.5e: a server reaches the address that it holds through "lo", which Keepalived refuses: its interface is the one that has the address
  if [ "$dev" = lo ]; then dev=$(ip -o -4 addr show | awk -v a="$1" 'index($4, a "/") == 1 {print $2; exit}'); fi
  [ -n "$dev" ] && [ -n "$src" ] || return 1
  pfx=$(ip -o -4 addr show dev "$dev" | awk -v s="$src" '$4 ~ "^"s"/" {split($4, a, "/"); print a[2]}' | head -1)
  echo "$dev $src ${pfx:-24}"
}

# 2.6d: true when two IPv4 addresses are in the same subnet of this prefix length (Jerem's lab, 21 December 2026: a moving address
# of another subnet was taken, held by Keepalived on the card, and reached from the server only)
same_net() {
  local a b p=$3 x m=0
  IFS=. read -r -a x <<< "$1"; a=$(( (x[0] << 24) + (x[1] << 16) + (x[2] << 8) + x[3] ))
  IFS=. read -r -a x <<< "$2"; b=$(( (x[0] << 24) + (x[1] << 16) + (x[2] << 8) + x[3] ))
  [ "$p" -gt 0 ] && m=$(( (0xFFFFFFFF << (32 - p)) & 0xFFFFFFFF ))
  [ $(( a & m )) -eq $(( b & m )) ]
}

# keepalived.conf for: ADDRESS PREFIX DEV SRC PRIORITY PASSWORD HTTP_PORT [PEER ...]. Printed, so that it can be checked.
conf() {
  local vip=$1 pfx=$2 dev=$3 src=$4 prio=$5 pass=$6 port=$7; shift 7
  # the VRRP number: from the last part of the address, unless VIP_VRID is set (when the VLAN uses that number already)
  local vrid=${VIP_VRID:-$(( $(echo "$vip" | cut -d. -f4) % 254 + 1 ))}
  cat <<CONF
# Written by IT Factory (scripts/ha.sh). The moving address of IT Factory: on the server whose IT Factory answers
# /health and whose database takes changes. Each server of IT Factory has this file; only the priority and the peers differ.
global_defs {
    enable_script_security
    script_user root
    router_id it-factory-$(hostname -s)
}

vrrp_script chk_it_factory {
    script "$CHECK $port"
    interval 3
    timeout 4
    fall 2
    rise 2
}

vrrp_instance IT_FACTORY {
    state BACKUP
    nopreempt
    interface $dev
    virtual_router_id $vrid
    priority $prio
    advert_int 1
    authentication {
        auth_type PASS
        auth_pass $pass
    }
$(if [ $# -gt 0 ]; then
    echo "    unicast_src_ip $src     # with other servers: only to them, never multicast"
    echo "    unicast_peer {"
    for p in "$@"; do echo "        $p"; done
    echo "    }"
  else
    echo "    # one server: no peer yet (Deployment and recovery adds them)"
  fi)
    virtual_ipaddress {
        $vip/$pfx dev $dev
    }
    track_script {
        chk_it_factory
    }
}
CONF
}

# The VRRP password: Keepalived takes 8 characters at most, and its config test refuses a longer one. 2.3a to 2.4e wrote 12
# (found on Jerem's first server, 18 December): an existing one is cut to its first 8, the same on every server.
vrrp_pass() {
  local p=${1:-$(head -c 4 /dev/urandom | od -An -tx1 | tr -d ' \n')}
  echo "${p:0:8}"
}

check_script() {
  install -d -m 755 "$(dirname "$CHECK")"
  cat > "$CHECK" <<'CHK'
#!/bin/sh
# Keepalived asks it every 3 seconds: IT Factory answers /health (and /health says no when its database is read-only).
exec /usr/bin/curl -sf --noproxy '*' -m 3 -o /dev/null "http://127.0.0.1:${1:-80}/health"
CHK
  chmod 755 "$CHECK"
  chown root:root "$CHECK"
}

# vip ADDRESS: this server holds the moving address, or (2.3b) joins it. HA_JOIN=1: another server holds it already, and
# this one waits as backup. HA_PRIORITY and HA_PEERS (addresses separated by spaces) change what vip.conf says.
vip() {
  local vip=${1:-} w dev src pfx pass port prio peers want_prio=${HA_PRIORITY:-} want_peers=${HA_PEERS-unset}
  [ "$(id -u)" = 0 ] || die "Run it with sudo."
  [ -f .env ] || die "Run scripts/setup.sh first."
  is_v4 "$vip" || die "Give the moving address, such as: sudo bash scripts/ha.sh vip 10.68.40.70"
  w=$(where "$vip") || die "This server has no route to $vip."
  read -r dev src pfx <<< "$w"
  [ "$src" != "$vip" ] || die "$vip is the address of this server. The moving address must be a free address of the same subnet."
  same_net "$vip" "$src" "$pfx" || die "$vip is not in the subnet of this server ($src/$pfx): other machines could not reach it here. Choose a free address of $src/$pfx."
  if [ "${HA_JOIN:-}" != 1 ] && ! held "$vip" && ping -c 1 -W 1 "$vip" >/dev/null 2>&1; then
    die "$vip answers on the network already. Choose a free address of the subnet of $src."
  fi
  command -v keepalived >/dev/null || dnf -y -q install keepalived || die "Keepalived could not be installed: check the lab mirror (dnf repolist)."
  # shellcheck source=/dev/null
  if [ -f "$SECRET" ]; then . "$SECRET"; fi
  pass=$(vrrp_pass "${VIP_PASS:-}")
  port=$(get HTTP_PORT); port=${port:-80}
  prio=${want_prio:-${VIP_PRIORITY:-150}}
  if [ "$want_peers" = unset ]; then peers=${VIP_PEERS:-}; else peers=$want_peers; fi
  check_script
  # shellcheck disable=SC2086
  (umask 077; conf "$vip" "$pfx" "$dev" "$src" "$prio" "$pass" "$port" $peers > "$CONF.new")
  # 2.5e: checked before it takes the place of the one in use, which a refusal must leave as it is
  keepalived -t -f "$CONF.new" >/dev/null 2>&1 || die "Keepalived refused $CONF.new, and goes on with its settings of before: sudo keepalived -t -f $CONF.new"
  mv -f "$CONF.new" "$CONF"
  (umask 077; printf 'VIP=%s\nVIP_PASS=%s\nVIP_PRIORITY=%s\nVIP_PEERS="%s"\nVIP_VRID=%s\n' "$vip" "$pass" "$prio" "$peers" "${VIP_VRID:-}" > "$SECRET")
  # Flow logs and the web ports may be published on the moving address by each server, held or not
  echo 'net.ipv4.ip_nonlocal_bind = 1' > /etc/sysctl.d/91-it-factory-vip.conf
  sysctl -q -p /etc/sysctl.d/91-it-factory-vip.conf
  if systemctl is-active -q firewalld; then
    firewall-cmd -q --permanent --add-rich-rule='rule protocol value="vrrp" accept' || true
    firewall-cmd -q --reload
  fi
  set_env ITFACTORY_VIP "$vip"
  if [[ ",$(get COMPOSE_PROFILES)," == *",flows,"* ]]; then set_env FLOWS_ADDRESS "$vip"; fi
  systemctl enable -q --now keepalived
  if held "$vip"; then systemctl reload keepalived; else systemctl restart keepalived; fi   # 2.3b: the holder keeps the address
  if [ "${HA_JOIN:-}" = 1 ]; then
    echo "Keepalived waits here as backup for $vip (priority $prio)."
    return 0
  fi
  if [ -n "$(docker compose ps -q app 2>/dev/null)" ]; then docker compose up -d >/dev/null 2>&1 || true; fi  # the add-ons follow the new address
  for _ in $(seq 1 20); do held "$vip" && break; sleep 2; done
  if held "$vip"; then
    echo "The moving address $vip is on this server ($src, $dev)."
  else
    echo "Keepalived runs, but $vip is not on this server yet: IT Factory must answer on http://127.0.0.1:$port/health. See: sudo bash scripts/ha.sh status"
  fi
  [ -n "${HA_JOB:-}" ] && return 0
  cat <<EOT

Now:
1. Point the DNS name $(get ITFACTORY_HOST) to $vip (not to $src).
2. In each Prism Central, Syslog Server: send to $vip, port $(fp=$(get FLOWS_PORT); echo "${fp:-5514}").
3. A server added later with Deployment and recovery joins this address.
EOT
}

status() {
  local vip
  vip=$(get ITFACTORY_VIP)
  [ -n "$vip" ] || { echo "No moving address: IT Factory is reached at the address of this server. To add one: sudo bash scripts/ha.sh vip 10.68.40.70"; return 0; }
  echo "Moving address: $vip"
  if held "$vip"; then echo "Held by:        this server ($(hostname -s))"; else echo "Held by:        another server (or nobody)"; fi
  echo "Keepalived:     $(systemctl is-active keepalived 2>/dev/null || true)"
  echo "IT Factory:     $(curl -sf --noproxy '*' -m 3 "http://127.0.0.1:$(get HTTP_PORT || echo 80)/health" 2>/dev/null || echo 'no answer')"
  journalctl -u keepalived -n 5 --no-pager 2>/dev/null | sed 's/^/  /' || true
}

vip_off() {
  [ "$(id -u)" = 0 ] || die "Run it with sudo."
  systemctl disable -q --now keepalived 2>/dev/null || true
  rm -f "$CONF" "$SECRET" /etc/sysctl.d/91-it-factory-vip.conf
  sed -i '/^ITFACTORY_VIP=/d' .env
  echo "The moving address is off. Point the DNS name $(get ITFACTORY_HOST) and the syslog of each Prism Central to this server again."
}

# ---------- 2.3b: Deployment and recovery
SSHDIR=${HA_SSHDIR:-/etc/it-factory/ssh}  # HA_*: other places, for the tests
KEY=$SSHDIR/it-factory-servers          # the servers' key: root only on each server, and sealed in the vault of IT Factory
KNOWN=$SSHDIR/known_hosts              # host keys, pinned when a server is added (its fingerprint compared on its console)
HAJSON=${HA_JSON:-/etc/it-factory/ha.json}  # the servers, as the page shows them (the updater gives it to IT Factory)
REMOTE=/usr/local/sbin/it-factory-ha   # this script, on the other servers
HUSER=${HA_USER:-sysadmin}             # the account of each server that runs it, through sudo, with the key
SECRETS=${HA_SECRETS:-/run/it-factory-ha}
REPL=/etc/it-factory/replication
[[ "$HUSER" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || die "HA_USER is not a user name."
is_name() { [[ "$1" =~ ^[a-z][a-z0-9-]{0,31}$ ]]; }
is_site() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9\ .,\(\)\'-]{0,59}$ ]]; }
is_fp() { [[ "$1" =~ ^SHA256:[A-Za-z0-9+/]{43}$ ]]; }
is_dns() { [[ "$1" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]] && [ "${#1}" -le 253 ]; }
need_root() { [ "$(id -u)" = 0 ] || die "Run it with sudo."; }
steps() { local IFS='|'; echo "STEPS $*"; }   # for the page: every step, first
step() { echo "STEP $1 $2"; }                  # the step that starts now
SSHO=(-o IdentitiesOnly=yes -o "UserKnownHostsFile=$KNOWN" -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o LogLevel=ERROR)

# The one-shot file of this job, given by the page: read once, then removed. Never printed.
secret() {
  local f="$SECRETS/${HA_JOB:-none}.$1" v
  [ -f "$f" ] || die "The page gave no $2, or it was used already. Ask again from the page."
  v=$(cat "$f")
  rm -f "$f"
  printf '%s' "$v"
}

# 2.4b: an optional one-shot file of this job (who asked it): empty when the page gave none
secret_maybe() {
  local f="$SECRETS/${HA_JOB:-none}.$1" v=""
  if [ -f "$f" ]; then v=$(head -c 320 "$f" | tr -d '\n'); rm -f "$f"; fi
  printf '%s' "$v"
}

# An op of it-factory-ha on another server, with a key (the servers' key by default). Each word is quoted for the other side.
on_key() {
  local k=$1 ip=$2
  shift 2
  ssh -i "$k" "${SSHO[@]}" -o BatchMode=yes "$HUSER@$ip" "sudo -n $REMOTE $(printf '%q ' "$@")"
}
on() { on_key "$KEY" "$@"; }
pg_base() { get POSTGRES_BASE | grep . || echo postgres:18; }   # 2.5f: the image of PostgreSQL that every server can get (it-factory-pg:local is built on each one)
PITR_REPO=${PITR_REPO:-/etc/it-factory/pitr-repo.env}   # 2.5f: Restore to any minute is on (scripts/pitr.sh)
pitr_join() {  # IP: a server that joins takes pgBackRest's settings, if Restore to any minute is on
  [ -s "$PITR_REPO" ] || return 0
  bash scripts/pitr.sh join "$1" || echo "$1 did not take the settings of Restore to any minute: Maintenance, Restore to any minute, Turn it on again."
}

# The servers: init NAME IP SITE | add NAME IP SITE ROLE | role NAME ROLE | drop NAME | get NAME | others | count | list
#   2.3b, three servers: whois IP | ips | members (name=ip ...) | mode patroni
#   2.5e: primary (the address of the one that takes changes) | promoted IP ... (after a failover: this server, by one of its addresses)
hajson() {
  python3 - "$HAJSON" "$@" <<'PY'
import datetime, json, os, sys
path, op, *a = sys.argv[1:]
try:
    with open(path) as f:
        d = json.load(f)
except (OSError, ValueError):
    d = {}
sv = d.setdefault("servers", [])
now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
def save():
    tmp = path + ".part"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
if op == "init" and not sv:
    sv.append({"name": a[0], "ip": a[1], "site": a[2], "role": "primary", "added": now})
    save()
elif op == "add":
    sv[:] = [x for x in sv if x["name"] != a[0] and x["ip"] != a[1]] + [{"name": a[0], "ip": a[1], "site": a[2], "role": a[3], "added": now}]
    save()
elif op == "role":
    for x in sv:
        x["role"] = a[1] if x["name"] == a[0] else x["role"]
    save()
elif op == "drop":
    sv[:] = [x for x in sv if x["name"] != a[0]]
    save()
elif op == "get":
    print(" ".join(next(([x["ip"], x["role"]] for x in sv if x["name"] == a[0]), [])))
elif op == "replicas":
    print(" ".join(x["name"] for x in sv if x["role"] == "replica"))
elif op == "others":
    print(" ".join(x["ip"] for x in sv if x["ip"] != a[0]))
elif op == "count":
    print(len(sv))
elif op == "list":
    for x in sv:
        print(f'{x["name"]:12} {x["ip"]:15} {x["role"]:9} {x.get("site", "")}')
    if d.get("mode") == "patroni":
        print("PostgreSQL with Patroni and etcd on each server: roles change by themselves; see sudo docker compose exec pg patronictl list")
elif op == "primary":
    print(next((x["ip"] for x in sv if x["role"] == "primary"), ""))
elif op == "promoted":
    mine = next((x for x in sv if x["ip"] in a), None)
    if mine and mine["role"] != "primary":
        for x in sv:
            x["role"] = "down" if x["role"] == "primary" else x["role"]
        mine["role"] = "primary"
        save()
elif op == "whois":
    print(next((x["name"] for x in sv if x["ip"] == a[0]), ""))
elif op == "ips":
    print(" ".join(x["ip"] for x in sv))
elif op == "members":
    print(" ".join(f'{x["name"]}={x["ip"]}' for x in sv))
elif op == "mode":
    d["mode"] = a[0]
    save()
elif op == "ro-add":  # 2.4b: the read-only servers, apart: never in the moving address, etcd or Patroni
    ro = d.setdefault("readonly", [])
    ro[:] = [x for x in ro if x["name"] != a[0] and x["ip"] != a[1]] + [{"name": a[0], "ip": a[1], "site": a[2], "added": now}]
    save()
elif op == "ro-drop":
    d["readonly"] = [x for x in d.get("readonly", []) if x["name"] != a[0]]
    save()
elif op == "ro-get":
    print(next((x["ip"] for x in d.get("readonly", []) if x["name"] == a[0]), ""))
elif op == "ro-ips":
    print(" ".join(x["ip"] for x in d.get("readonly", [])))
PY
}

# This server in the list, the first time: its name, its address towards the moving address, primary.
me_init() {
  local vip name src
  vip=$(get ITFACTORY_VIP)
  [ -n "$vip" ] || die "This server has no moving address yet: sudo bash scripts/ha.sh vip ADDRESS (DEPLOYMENT.md, step 4)."
  held "$vip" || die "Run it on the server that holds $vip: Deployment and recovery runs there."
  src=$(where "$vip" | awk '{print $2}')
  name=$(hostname -s | tr '[:upper:]' '[:lower:]')
  is_name "$name" || name=itf-1
  hajson init "$name" "$src" "${HA_SITE:-}"
  me_open "$src"
}

# 2.5f: Bring it back. After a failover by hand the old primary comes back (Nutanix starts a lost VM again by itself) and steps aside
# (itfactory/aside.py). From the page of the server that has the work now, it follows that one. Its own database of before is kept in a file there.
rejoin() {  # NAME
  need_root
  local name=$1 got ip role vip mine here there _
  is_name "$name" || die "Not a name."
  if ha3; then die "With three servers, $name follows the others by itself as soon as it is back."; fi
  [ "$(ha_mode)" != external ] || die "The servers use your PostgreSQL: $name works again as soon as it is back."
  got=$(hajson get "$name")
  [ -n "$got" ] || die "There is no server called $name."
  read -r ip role <<< "$got"
  case "$role" in
    down) ;;
    replica) if streams "$ip"; then die "$name follows this server already: there is nothing to bring back."; fi;;   # away too long, or the other one before take-work
    *) die "$name does not wait to come back ($role).";;
  esac
  vip=$(get ITFACTORY_VIP)
  held "$vip" || die "Run it on the server that holds $vip."
  mine=$(where "$vip" | awk '{print $2}')
  steps "Checks that $name answers" "Gives it this version" "Stops IT Factory on it, and keeps its database of before in a file" "Copies the database of this server to it" \
        "Joins the moving address, as backup" "Checks it"
  step 1 "Checks that $name answers"
  on "$ip" remote-ping || die "$name does not answer on $ip yet: start its VM, wait a minute, then try again. Nothing was changed."
  step 2 "Gives it this version"
  here=$(git -c safe.directory='*' rev-parse HEAD)
  there=$(on "$ip" remote-commit)
  if [ "$here" != "$there" ]; then send_code "$ip"; else echo "$name runs this version already."; fi
  step 3 "Stops IT Factory on it, and keeps its database of before in a file"
  on "$ip" remote-park
  step 4 "Copies the database of this server to it"
  send_secrets "$ip"
  replicate "$ip"
  [ "$here" = "$there" ] || on "$ip" remote-build
  step 5 "Joins the moving address, as backup"
  HA_PEERS="$ip" vip "$vip" > /dev/null
  on "$ip" remote-vip "$vip" 100 "$mine"
  step 6 "Checks it"
  for _ in $(seq 1 30); do streams "$ip" && break; sleep 2; done
  streams "$ip" || die "$name does not receive the changes of this database: on $name, cd /opt/it-factory && sudo docker compose logs --tail 50 db"
  hajson role "$name" replica
  sync_list
  pitr_join "$ip"
  on "$ip" remote-check || echo "$name follows this server. Look at the lines PROBLEM above when you have the time."
  echo "$name ($ip) follows this server again. To give it the work back: Make it the primary."
  echo "RESULT {\"back\": \"$name\"}"
}

# 2.5e: the other servers reach this one as it reaches them, for the day one of them is the primary: the servers' key opens the same account, its sudo
# rule allows this script only, and the host key of this server is in the list that they get. Its own password sign-in stays as it is.
me_open() {  # THE ADDRESS OF THIS SERVER
  local ip=$1 home host=${HA_HOSTKEY:-/etc/ssh/ssh_host_ed25519_key.pub}
  [ -s "$KEY.pub" ] || return 0
  if ! getent passwd "$HUSER" > /dev/null; then
    useradd -m -s /bin/bash -c "IT Factory: its other servers, with their key only" "$HUSER"
    echo "The account $HUSER is made on $(hostname -s), with no password: the other servers of IT Factory use it, with their key."
  fi
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  install -d -m 700 -o "$HUSER" -g "$(id -gn "$HUSER")" "$home/.ssh"
  touch "$home/.ssh/authorized_keys"
  grep -v ' it-factory-servers$' "$home/.ssh/authorized_keys" > "$home/.ssh/authorized_keys.new" || true
  cat "$KEY.pub" >> "$home/.ssh/authorized_keys.new"
  chown "$HUSER:" "$home/.ssh/authorized_keys.new"
  chmod 600 "$home/.ssh/authorized_keys.new"
  mv -f "$home/.ssh/authorized_keys.new" "$home/.ssh/authorized_keys"
  if command -v restorecon > /dev/null; then restorecon -R "$home/.ssh" || true; fi
  install -m 755 -o root -g root scripts/ha.sh "$REMOTE.new"
  mv -f "$REMOTE.new" "$REMOTE"
  printf '%s ALL=(root) NOPASSWD: %s\n' "$HUSER" "$REMOTE" > /etc/sudoers.d/it-factory.new
  chmod 440 /etc/sudoers.d/it-factory.new
  visudo -cf /etc/sudoers.d/it-factory.new > /dev/null || die "The sudo rule could not be written."
  mv -f /etc/sudoers.d/it-factory.new /etc/sudoers.d/it-factory
  [ -s "$host" ] || die "This server has no ed25519 host key: sudo ssh-keygen -A"
  touch "$KNOWN"
  chmod 644 "$KNOWN"
  ssh-keygen -R "$ip" -f "$KNOWN" > /dev/null 2>&1 || true
  rm -f "$KNOWN.old"
  printf '%s %s\n' "$ip" "$(awk '{print $1, $2; exit}' "$host")" >> "$KNOWN"
}

me_close() {  # the last other server left: the door that me_open made goes too
  local home
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  if [ -n "$home" ] && [ -f "$home/.ssh/authorized_keys" ]; then sed -i '/ it-factory-servers$/d' "$home/.ssh/authorized_keys"; fi
  rm -f /etc/sudoers.d/it-factory "$REMOTE"
}

# The list goes to every other server too, with the host keys (2.5e), so that whichever server is the primary later has them.
sync_list() {
  local ip mine
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  for ip in $(hajson others "$mine"); do give_list "$ip" || echo "Could not give the list of servers to $ip (not reachable now)."; done
}
give_list() { on "$1" remote-known < "$KNOWN" > /dev/null 2>&1 && on "$1" remote-list < "$HAJSON" > /dev/null 2>&1; }

hostkey() {  # IP: the fingerprint of its ed25519 host key, for the person to compare with the console of the VM
  local ip=$1 line
  is_v4 "$ip" || die "Not an address."
  line=$(ssh-keyscan -T 6 -t ed25519 "$ip" 2>/dev/null | grep -v '^#' | head -1 || true)
  [ -n "$line" ] || die "$ip does not answer on SSH (port 22), or has no ed25519 host key."
  echo "FINGERPRINT $(ssh-keygen -lf - <<< "$line" | awk '{print $2}')"
  echo "On the console of the VM: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub"
}

pin() {  # IP FINGERPRINT: the host key read now must be the one trusted in the page, then it is kept
  local ip=$1 fp=$2 line got
  line=$(ssh-keyscan -T 6 -t ed25519 "$ip" 2>/dev/null | grep -v '^#' | head -1 || true)
  [ -n "$line" ] || die "$ip does not answer on SSH (port 22)."
  got=$(ssh-keygen -lf - <<< "$line" | awk '{print $2}')
  [ "$got" = "$fp" ] || die "The host key of $ip is $got, not the one trusted in the page ($fp). Nothing was changed."
  install -d -m 700 "$SSHDIR"
  touch "$KNOWN"
  chmod 644 "$KNOWN"
  ssh-keygen -R "$ip" -f "$KNOWN" >/dev/null 2>&1 || true
  rm -f "$KNOWN.old"
  echo "$line" >> "$KNOWN"
  echo "Host key of $ip trusted: $got"
}

key_install() {  # the servers' key made by IT Factory: root only here; with servers added, it replaces the old one on each
  need_root
  local f="$SECRETS/${HA_JOB:-none}.key" old="" ip mine
  [ -s "$f" ] || die "The page gave no key, or it was used already."
  install -d -m 700 "$SSHDIR"
  [ -s "$KEY.pub" ] && old=$(cat "$KEY.pub")
  (umask 077; cat "$f" > "$KEY.new")
  rm -f "$f"
  if ! ssh-keygen -y -f "$KEY.new" > "$KEY.new.pub" 2>/dev/null; then rm -f "$KEY.new" "$KEY.new.pub"; die "This is not an SSH private key."; fi
  sed -i 's/$/ it-factory-servers/' "$KEY.new.pub"
  if [ -s "$HAJSON" ] && [ -n "$old" ]; then
    mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
    for ip in $(hajson others "$mine"); do   # the new key on each, checked, before the old one goes
      on "$ip" remote-addkey "$(cat "$KEY.new.pub")" || { rm -f "$KEY.new" "$KEY.new.pub"; die "$ip did not take the new key: the old one stays everywhere."; }
      on_key "$KEY.new" "$ip" remote-ping > /dev/null || { rm -f "$KEY.new" "$KEY.new.pub"; die "The new key does not open $ip: the old one stays everywhere."; }
    done
    for ip in $(hajson others "$mine"); do on_key "$KEY.new" "$ip" remote-dropkey "$old" || echo "The old key is still on $ip."; done
  fi
  mv -f "$KEY.new" "$KEY"
  mv -f "$KEY.new.pub" "$KEY.pub"
  chmod 600 "$KEY"
  chmod 644 "$KEY.pub"
  if [ -s "$HAJSON" ]; then
    mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
    if [ "$(hajson count)" -gt 1 ]; then me_open "$mine"; fi
    for ip in $(hajson others "$mine"); do on "$ip" remote-key < "$KEY" > /dev/null || echo "Could not keep the new key on $ip."; done
  fi
  echo "FINGERPRINT $(ssh-keygen -lf "$KEY.pub" | awk '{print $2}')"
}

check_key() {  # every other server: key sign-in, sudo for this script only, password sign-in off
  local ip mine bad=0
  [ -s "$KEY" ] || die "There is no servers' key on this server yet."
  [ -s "$HAJSON" ] || { echo "No other server yet."; return 0; }
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  for ip in $(hajson others "$mine"); do
    if out=$(on "$ip" remote-ping 2>&1); then echo "OK $ip: $out"; else echo "NO $ip: ${out:-no answer}"; bad=1; fi
  done
  echo "RESULT {\"checked\": true, \"bad\": $bad}"
  return "$bad"
}

# With the typed password, once: the key for the account, then this script and its sudo rule. Then checked with the key.
bootstrap() {  # IP [PASSWORD]: without a password, the one-shot file of the page gives it
  local ip=$1 pw=${2:-} ask b64 script
  if on "$ip" remote-ping > /dev/null 2>&1; then   # an earlier try left the key and the sudo rule (host key pinned in step 1)
    echo "The servers' key opens $ip already: its password is not needed."
    return 0
  fi
  [ -n "$pw" ] || pw=$(secret pw "password of $HUSER")
  ask=$(mktemp)
  chmod 700 "$ask"
  # shellcheck disable=SC2016  # the helper prints $HA_PW when ssh asks, so the password is never on a command line
  printf '#!/bin/sh\nprintf "%%s\\n" "$HA_PW"\n' > "$ask"
  # shellcheck disable=SC2016  # the command runs on the other server
  if ! HA_PW="$pw" SSH_ASKPASS="$ask" SSH_ASKPASS_REQUIRE=force DISPLAY=none setsid -w ssh "${SSHO[@]}" -o PubkeyAuthentication=no \
      -o PreferredAuthentications=password,keyboard-interactive -o NumberOfPasswordPrompts=1 "$HUSER@$ip" \
      'umask 077; mkdir -p ~/.ssh; k=$(cat); touch ~/.ssh/authorized_keys; grep -qxF "$k" ~/.ssh/authorized_keys || printf "%s\n" "$k" >> ~/.ssh/authorized_keys' < "$KEY.pub"; then
    rm -f "$ask"
    die "$ip refused $HUSER with this password, or does not allow password sign-in. Nothing was changed there. If it was a server of IT Factory before, password sign-in is off: on its console, sudo rm -f /etc/ssh/sshd_config.d/00-it-factory.conf && sudo systemctl reload sshd"
  fi
  rm -f "$ask"
  b64=$(base64 -w0 < "$0")
  script=$(cat <<EOS
set -e
echo '$b64' | base64 -d > $REMOTE.new
chmod 755 $REMOTE.new && chown root:root $REMOTE.new && mv -f $REMOTE.new $REMOTE
echo '$HUSER ALL=(root) NOPASSWD: $REMOTE' > /etc/sudoers.d/it-factory.new
chmod 440 /etc/sudoers.d/it-factory.new
visudo -cf /etc/sudoers.d/it-factory.new > /dev/null
mv -f /etc/sudoers.d/it-factory.new /etc/sudoers.d/it-factory
EOS
)
  # sudo reads the password on the first line, then bash runs the rest as root
  if ! { printf '%s\n' "$pw"; printf '%s\n' "$script"; } | ssh -i "$KEY" "${SSHO[@]}" -o BatchMode=yes "$HUSER@$ip" "sudo -S -p '' bash -s" > /dev/null; then
    die "$HUSER may not use sudo on $ip, or the key does not open it: nothing was turned off there."
  fi
  pw=""
  on "$ip" remote-ping || die "The key or sudo does not work on $ip: password sign-in stays on there."
}

send_code() {  # IP [COMMIT]: the code of this server, from a bundle (at its commit, or COMMIT): no access to GitLab needed there
  local ip=$1 commit=${2:-} b origin
  b=$(mktemp --suffix=.bundle)
  git -c safe.directory='*' bundle create "$b" --all 2> /dev/null
  origin=$(git -c safe.directory='*' config --get remote.origin.url || true)
  [[ "$origin" =~ ^(git@|https://|ssh://)[A-Za-z0-9@:/._~-]+$ ]] || origin=""   # 2.5e: installed from the file of the full package: no address to give
  on "$ip" remote-code "${commit:-$(git -c safe.directory='*' rev-parse HEAD)}" ${origin:+"$origin"} < "$b"
  rm -f "$b"
}

send_secrets() {  # the master key, .env, the moving address, the signers of updates and the servers' key, root only there
  local ip=$1 t
  t=$(mktemp -d)
  cp /etc/it-factory/master.key "$t/master.key"
  if [ -s /etc/it-factory/vault/vault.key ]; then cp /etc/it-factory/vault/vault.key "$t/vault.key"; fi   # 2.4b: full servers only
  cp .env "$t/env"
  cp "$SECRET" "$t/vip.conf"
  if [ -s /etc/it-factory/update-signers ]; then cp /etc/it-factory/update-signers "$t/update-signers"; else : > "$t/update-signers"; fi
  cp "$KEY" "$t/servers-key"
  cp "$KEY.pub" "$t/servers-key.pub"
  cp "$KNOWN" "$t/known_hosts"
  tar -C "$t" -c . | base64 -w0 | on "$ip" remote-secrets
  rm -rf "$t"
}

replicate() {  # IP: this database sends its changes to the new server, which is copied first (replica.sh, without questions)
  local ip=$1 me pwf
  me=$(where "$ip" | awk '{print $2}')
  pwf=$(mktemp)
  REPLICA_B=$ip REPLICA_A=$me REPLICA_PWFILE=$pwf bash scripts/replica.sh primary
  { base64 -w0 < "$REPL/server.crt"; echo; cat "$pwf"; get DB_PASSWORD; } | on "$ip" remote-standby "$me"
  rm -f "$pwf"
}

streams() {  # IP: that server receives the changes of this database now (two servers)
  [ "$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT count(*) > 0 FROM pg_stat_replication WHERE client_addr = '$1' AND state = 'streaming'" 2> /dev/null)" = t ]
}

add() {  # IP NAME SITE FINGERPRINT: a second server, a streaming replica with its add-ons ready (scenario 2)
  need_root
  local ip=$1 name=$2 site=$3 fp=$4 vip mine _
  if ! { is_v4 "$ip" && is_name "$name" && is_site "$site" && is_fp "$fp"; }; then die "Give an address, a name, a site and the fingerprint read in the page."; fi
  [ -s "$KEY" ] || die "Make the servers' key first: Deployment and recovery, The servers' SSH key."
  if ha3; then add_ha3 "$@"; return; fi   # 2.3b: with Patroni, a server joins the others
  [ "$(ha_mode)" != external ] || die "With your own PostgreSQL, another server is installed as in DEPLOYMENT.md, 5.5: the same DATABASE_URL, the master key."
  me_init
  if [[ "$(hajson get "$name")" == *" joining" ]]; then hajson drop "$name"; fi   # 2.5e: an earlier try stopped halfway: it starts again, from the first step
  [ "$(hajson count)" -lt 2 ] || die "There are two servers already. A third one comes with Add two servers (Patroni and etcd)."
  [ "$(hajson get "$name")" = "" ] || die "A server is called $name already."
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  steps "Checks the host key of $ip" "Adds the servers' SSH key and checks it" "Turns password sign-in off" "Checks the server" "Installs Docker" \
        "Copies IT Factory, its master key and its settings" "Streams the database" "Builds the add-ons, ready for a failover" "Joins the moving address, as backup" "Checks it"
  step 1 "Checks the host key of $ip"
  pin "$ip" "$fp"
  step 2 "Adds the servers' SSH key and checks it"
  bootstrap "$ip"
  step 3 "Turns password sign-in off"
  on "$ip" remote-harden
  on "$ip" remote-ping > /dev/null || die "The key does not open $ip any more: look at /etc/ssh/sshd_config.d/00-it-factory.conf on its console."
  step 4 "Checks the server"
  on "$ip" remote-checks "$vip"
  step 5 "Installs Docker"
  on "$ip" remote-docker
  step 6 "Copies IT Factory, its master key and its settings"
  send_code "$ip"
  send_secrets "$ip"
  step 7 "Streams the database"
  hajson add "$name" "$ip" "$site" joining
  replicate "$ip"
  step 8 "Builds the add-ons, ready for a failover"
  on "$ip" remote-build
  step 9 "Joins the moving address, as backup"
  HA_PEERS="$ip" vip "$vip" > /dev/null
  on "$ip" remote-vip "$vip" 100 "$mine"
  step 10 "Checks it"
  for _ in $(seq 1 30); do streams "$ip" && break; sleep 2; done
  streams "$ip" || die "$name does not receive the changes of this database: on $name, cd /opt/it-factory && sudo docker compose logs --tail 50 db"
  hajson role "$name" replica
  sync_list
  pitr_join "$ip"
  on "$ip" remote-check || echo "$name follows this server. Look at the lines PROBLEM above when you have the time."   # 2.5e: they do not undo it
  echo "$name ($ip) is a streaming replica. Failover: Make it the primary, or on it: sudo bash scripts/standby.sh failover"
  echo "RESULT {\"added\": \"$name\"}"
}

# ---------- 2.4b: read-only servers (Maintenance, Deployment and recovery, Add a read-only server)

app_cert() {  # the certificate of this server's page, that a read-only server checks when it asks for its keys
  docker compose exec -T app python -m itfactory https-cert
}

readonly_add() {  # IP NAME SITE FINGERPRINT DNS yes|no: a full IT Factory on its own VM, a live copy, every change refused, no key on its disk
  need_root
  local ip=$1 name=$2 site=$3 fp=$4 dns=$5 auto=$6 vip mine url port idpub pwf by
  if ! { is_v4 "$ip" && is_name "$name" && is_site "$site" && is_fp "$fp" && is_dns "$dns" && [[ "$auto" =~ ^(yes|no)$ ]]; }; then
    die "Give an address, a name, a site, the fingerprint read in the page, its DNS name, and yes or no."
  fi
  [ -s "$KEY" ] || die "Make the servers' key first: Deployment and recovery, The servers' SSH key."
  if ha3; then die "With three servers (Patroni), a read-only server comes once it was tried on the check cluster (ROADMAP)."; fi
  [ "$(ha_mode)" != external ] || die "With your own PostgreSQL, a read-only server uses its replication: not in 2.4b."
  [ "$(cat "$REPL/role" 2> /dev/null)" != standby ] || die "Run it on the primary."
  me_init
  [ -z "$(hajson get "$name")" ] && [ -z "$(hajson ro-get "$name")" ] || die "A server is called $name already."
  by=$(secret_maybe by)
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$ip" | awk '{print $2}')
  is_v4 "$mine" || die "No address of this server reaches $ip."
  port=$(get HTTPS_PORT)
  url="https://$(get ITFACTORY_HOST)$([ -z "$port" ] || [ "$port" = 443 ] || echo ":$port")"
  steps "Checks the host key of $ip" "Adds the servers' SSH key and checks it, then turns password sign-in off" "Checks the server: no swap, core dumps off, the time" \
        "Installs Docker" "Copies IT Factory, with no key file" "Makes its certificate and its own identity key" "Streams the database" "Starts locked, and asks the primary for its keys"
  step 1 "Checks the host key of $ip"
  pin "$ip" "$fp"
  step 2 "Adds the servers' SSH key and checks it, then turns password sign-in off"
  bootstrap "$ip"
  on "$ip" remote-harden
  on "$ip" remote-ping > /dev/null || die "The key does not open $ip any more: look at /etc/ssh/sshd_config.d/00-it-factory.conf on its console."
  step 3 "Checks the server: no swap, core dumps off, the time"
  on "$ip" remote-checks "$vip" readonly
  step 4 "Installs Docker"
  on "$ip" remote-docker
  step 5 "Copies IT Factory, with no key file"
  send_code "$ip"
  step 6 "Makes its certificate and its own identity key"
  idpub=$(on "$ip" remote-ro-identity "$name" "$dns" "$ip" | tail -1)
  [[ "$idpub" =~ ^[A-Za-z0-9+/]{43}=$ ]] || die "$name did not make its identity key."
  app_cert | on "$ip" remote-ro-ca
  docker compose exec -T app python -m itfactory readonly-add "$name" "$ip" "$site" "$idpub" "$dns" "$auto" --by "${by:-scripts/ha.sh}"
  step 7 "Streams the database"
  pwf=$(mktemp)
  if ! REPLICA_A=$mine REPLICA_PWFILE=$pwf bash scripts/replica.sh readonly "$name" "$ip"; then
    rm -f "$pwf"
    docker compose exec -T app python -m itfactory readonly-remove "$name" --by "${by:-scripts/ha.sh}" > /dev/null 2>&1 || true
    die "The database could not stream to $name."
  fi
  { cat "$pwf"; printf '%s\n' "$url"; grep -E '^(TZ|HTTP_PORT|HTTPS_PORT|POSTGRES_IMAGE|BASE_IMAGE|PIP_INDEX_URL|ITFACTORY_IMAGE|PATRONI_IMAGE)=' .env |
    sed "s#^POSTGRES_IMAGE=it-factory-pg:local\$#POSTGRES_IMAGE=$(pg_base)#" || true; } | on "$ip" remote-ro-settings "$name" "$dns"
  { base64 -w0 < "$REPL/server.crt"; echo; cat "$pwf"; } | on "$ip" remote-ro-standby "$mine" "$name"
  rm -f "$pwf"
  step 8 "Starts locked, and asks the primary for its keys"
  on "$ip" remote-build
  on "$ip" remote-ro-up
  hajson ro-add "$name" "$ip" "$site"
  sync_list
  echo "$name ($ip) is a read-only server, locked: Deployment and recovery shows its ask, with the fingerprint of its locked page."
  echo "RESULT {\"added\": \"$name\"}"
}

readonly_remove() {  # NAME: a read-only server leaves: its account and slot go here, its keys and the servers' key there
  need_root
  local name=$1 ip by
  is_name "$name" || die "Not a name."
  ip=$(hajson ro-get "$name")
  by=$(secret_maybe by)
  steps "Stops it, so that it holds no key" "Drops its account and its slot here" "Takes the servers' key off it" "Forgets it here"
  step 1 "Stops it, so that it holds no key"
  if [ -n "$ip" ]; then on "$ip" remote-leave || echo "$ip did not answer. When it comes back, stop IT Factory on it: sudo bash /opt/it-factory/scripts/ha.sh remote-leave"; fi
  step 2 "Drops its account and its slot here"
  bash scripts/replica.sh readonly-off "$name"
  step 3 "Takes the servers' key off it"
  if [ -n "$ip" ]; then
    on "$ip" remote-unkey || echo "The key could not be taken off $ip: it did not answer."
    ssh-keygen -R "$ip" -f "$KNOWN" > /dev/null 2>&1 || true
    rm -f "$KNOWN.old"
  fi
  step 4 "Forgets it here"
  docker compose exec -T app python -m itfactory readonly-remove "$name" --by "${by:-scripts/ha.sh}"
  hajson ro-drop "$name"
  sync_list
  echo "RESULT {\"removed\": \"$name\"}"
}

r_ro_identity() {  # NAME DNS IP: its certificate for people (its own name), and its identity key; prints the public part
  local name=$1 dns=$2 ip=$3 d=/etc/it-factory/readonly
  is_name "$name" && is_dns "$dns" && is_v4 "$ip" || die "Not a name, a DNS name and an address."
  install -d -m 755 "$d"
  if [ ! -s "$d/tls.key" ]; then  # self-signed until a certificate of your CA replaces tls.crt and tls.key (DEPLOYMENT, step 45)
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 825 -subj "/CN=$dns" \
      -addext "subjectAltName=DNS:$dns,IP:$ip" -keyout "$d/tls.key" -out "$d/tls.crt" 2> /dev/null
  fi
  if [ ! -s "$d/identity.pem" ]; then openssl genpkey -algorithm ed25519 -out "$d/identity.pem" 2> /dev/null; fi
  chown 10001:10001 "$d/tls.key" "$d/identity.pem"
  chmod 400 "$d/tls.key" "$d/identity.pem"
  chmod 444 "$d/tls.crt"
  openssl pkey -in "$d/identity.pem" -pubout -outform DER 2> /dev/null | tail -c 32 | base64 -w0
  echo
}

r_ro_ca() {  # the certificate of the primary's page, on standard input: what this server trusts when it asks for its keys
  local d=/etc/it-factory/readonly
  install -d -m 755 "$d"
  cat > "$d/primary-ca.pem.new"
  openssl x509 -in "$d/primary-ca.pem.new" -noout 2> /dev/null || { rm -f "$d/primary-ca.pem.new"; die "Not a certificate."; }
  chmod 444 "$d/primary-ca.pem.new"
  mv -f "$d/primary-ca.pem.new" "$d/primary-ca.pem"
}

r_ro_settings() {  # NAME DNS: .env of a read-only server; standard input: the password of ro_NAME, the address of the primary, then the settings it keeps
  local name=$1 dns=$2 pw url line
  is_name "$name" && is_dns "$dns" || die "Not a name and a DNS name."
  IFS= read -r pw
  IFS= read -r url
  [[ "$pw" =~ ^[A-Za-z0-9]{16,}$ && "$url" =~ ^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?$ ]] || die "Not a password and an address."
  cd /opt/it-factory
  (
    umask 077
    {
      echo "# Written by scripts/ha.sh readonly-add: the read-only server $name. No key file: its keys come into memory only."
      echo "ITFACTORY_HOST=$dns"
      echo "ITFACTORY_READONLY=1"
      echo "READONLY_NAME=$name"
      echo "PRIMARY_URL=$url"
      echo "RO_DB_USER=ro_${name//-/_}"
      echo "RO_DB_PASSWORD=$pw"
      echo "LOCAL_DB_PASSWORD=$(openssl rand -hex 24)"
      echo "DB_PASSWORD="
      echo "MASTER_KEY_FILE=/dev/null"
      echo "VAULT_KEY_DIR=/etc/it-factory/readonly/no-vault-key"
      echo "ITFACTORY_COPY_NAME=$name"
      echo "COMPOSE_PROFILES=builtin-db"
      echo "COMPOSE_FILE=docker-compose.yml:docker-compose.readonly.yml"
      while IFS= read -r line; do
        [[ "$line" =~ ^(TZ|HTTP_PORT|HTTPS_PORT|POSTGRES_IMAGE|BASE_IMAGE|PIP_INDEX_URL|ITFACTORY_IMAGE|PATRONI_IMAGE)=[^\;\&\|\`\$]*$ ]] && echo "$line"
      done
    } > .env
  )
  install -d -m 700 /etc/it-factory/readonly/no-vault-key
  echo "The settings of the read-only server $name are in /opt/it-factory/.env, root only."
}

r_ro_standby() {  # A NAME: its copy of the primary's database; standard input: the certificate of A (base64), the password of ro_NAME
  local a=$1 name=$2 crt pw
  is_v4 "$a" && is_name "$name" || die "Not an address and a name."
  IFS= read -r crt
  IFS= read -r pw
  install -d -m 755 "$REPL"
  base64 -d <<< "$crt" > "$REPL/primary.crt"
  cd /opt/it-factory
  printf '%s\n' "$pw" | REPLICA_YES=yes bash scripts/replica.sh ro-standby "$a" "$name"
}

r_ro_up() {  # IT Factory starts locked here, and asks the primary for its keys
  local said
  cd /opt/it-factory
  [ "$(get ITFACTORY_READONLY)" = 1 ] || die "This is not a read-only server."
  docker compose up -d > /dev/null
  for _ in $(seq 1 60); do
    said=$(curl -sk --noproxy '*' -m 3 "https://127.0.0.1:$(get HTTPS_PORT)/health" 2> /dev/null || true)
    if grep -q '"locked"' <<< "$said"; then echo "IT Factory runs on $(hostname -s), read-only and locked: it asks the primary for its keys."; return 0; fi
    sleep 3
  done
  die "IT Factory does not answer /health on $(hostname -s): sudo docker compose logs --tail 50 app keeper"
}

r_vault_key() {  # the vault key on standard input (base64 of the file): a full server only, root and IT Factory only
  local k
  cd /opt/it-factory
  [ "$(get ITFACTORY_READONLY)" != 1 ] || die "This is a read-only server: it never keeps a key on its disk."
  k=$(base64 -d)
  [[ "$k" =~ ^[A-Za-z0-9+/]{43}=$ ]] || die "Not a vault key."
  install -d -m 700 -o 10001 -g 10001 /etc/it-factory/vault
  (umask 077; printf '%s\n' "$k" > /etc/it-factory/vault/vault.key.new)
  chown 10001:10001 /etc/it-factory/vault/vault.key.new
  chmod 400 /etc/it-factory/vault/vault.key.new
  mv -f /etc/it-factory/vault/vault.key.new /etc/it-factory/vault/vault.key
  echo "The vault key is on $(hostname -s): sudo docker compose up -d --force-recreate app there takes it."
}

remove() {  # NAME: a replica leaves; it keeps its files, its VM is not deleted
  need_root
  local name=$1 got ip role vip mine
  is_name "$name" || die "Not a name."
  if ha3; then remove_ha3 "$name"; return; fi
  got=$(hajson get "$name")
  [ -n "$got" ] || die "There is no server called $name."
  read -r ip role <<< "$got"
  [ "$role" != primary ] || die "$name is the primary. Make another server the primary first."
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  [ "$ip" != "$mine" ] || die "$name holds the moving address and runs this page: on $name, sudo systemctl stop keepalived sends the address to another server, then remove $name from there."
  steps "Leaves the moving address" "Stops the replication, drops its slot" "Takes the servers' key off it" "Checks this server"
  step 1 "Leaves the moving address"
  if [ "$(ha_mode)" = external ]; then   # 2.3b: on your PostgreSQL, the servers left keep sharing the moving address
    on "$ip" remote-leave || echo "$ip did not answer: it is taken out here only. When it comes back, stop IT Factory on it: sudo bash /opt/it-factory/scripts/ha.sh remote-leave"
    hajson drop "$name"
    vip_all
  else
    HA_PEERS="" vip "$vip" > /dev/null
    on "$ip" remote-leave || echo "$ip did not answer: it is taken out here only. When it comes back, stop IT Factory on it: sudo bash /opt/it-factory/scripts/ha.sh remote-leave"
  fi
  step 2 "Stops the replication, drops its slot"
  if [ "$(cat "$REPL/role" 2>/dev/null)" = primary ]; then REPLICA_YES=yes bash scripts/replica.sh off; fi
  step 3 "Takes the servers' key off it"
  on "$ip" remote-unkey || echo "The key could not be taken off $ip: it did not answer."
  ssh-keygen -R "$ip" -f "$KNOWN" > /dev/null 2>&1 || true
  rm -f "$KNOWN.old"
  step 4 "Checks this server"
  hajson drop "$name"
  up_ok 120 || true
  forget "$name"
  if [ "$(hajson count)" -le 1 ]; then me_close; fi
  bash scripts/check.sh > /dev/null 2>&1 && echo "This server is fine." || echo "Look at: sudo bash scripts/check.sh"
  echo "RESULT {\"removed\": \"$name\"}"
}

primary() {  # NAME: a planned switchover; this server stops taking changes, NAME takes over, then follows it
  need_root
  local name=$1 got ip role vip mine here there lag port _
  is_name "$name" || die "Not a name."
  if ha3; then primary_ha3 "$name"; return; fi
  got=$(hajson get "$name")
  [ -n "$got" ] || die "There is no server called $name."
  read -r ip role <<< "$got"
  [ "$role" = replica ] || die "$name is not a replica now ($role)."
  vip=$(get ITFACTORY_VIP)
  held "$vip" || die "Run it on the server that holds $vip."
  mine=$(where "$vip" | awk '{print $2}')
  steps "Checks the version and the lag" "Stops IT Factory here" "Promotes $name" "Moves the moving address" "Makes this server its replica" "Checks with /health"
  step 1 "Checks the version and the lag"
  here=$(git -c safe.directory='*' rev-parse HEAD)
  there=$(on "$ip" remote-commit)
  [ "$here" = "$there" ] || die "$name runs another version of IT Factory ($there): update it first. Nothing was changed."
  me_open "$mine"
  give_list "$ip" || die "$name did not take the list of servers. Nothing was changed."
  step 2 "Stops IT Factory here"
  docker compose stop app flows ztf > /dev/null 2>&1 || true
  for _ in $(seq 1 60); do
    lag=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT coalesce(max(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)),-1) FROM pg_stat_replication" 2>/dev/null || echo -1)
    [ "$lag" = 0 ] && break
    sleep 1
  done
  if [ "$lag" != 0 ]; then docker compose up -d > /dev/null; die "$name did not catch up (lag $lag bytes): IT Factory started again here. Nothing was changed."; fi
  step 3 "Promotes $name"
  if ! on "$ip" remote-promote; then
    # 2.5e: never two databases that take changes, so IT Factory starts again here only when the one of NAME still follows
    if [ "$(on "$ip" remote-in-recovery 2> /dev/null | tail -1)" = t ]; then
      docker compose up -d > /dev/null
      die "$name did not take over: IT Factory started again here, and $name still follows. What it said is above."
    fi
    die "$name did not finish, and its database may take changes now: IT Factory stays stopped here. Look on $name: cd /opt/it-factory && sudo docker compose ps, then sudo bash scripts/check.sh"
  fi
  step 4 "Moves the moving address"
  for _ in $(seq 1 30); do held "$vip" || break; sleep 2; done
  held "$vip" && die "$vip is still here: see sudo bash scripts/ha.sh status, and on $name."
  step 5 "Makes this server its replica"
  follow "$name" "$ip" "$mine" "$vip"
  step 6 "Checks with /health"
  port=$(get HTTP_PORT)
  for _ in $(seq 1 45); do curl -sf --noproxy '*' -m 3 -o /dev/null "http://$vip:${port:-80}/health" && break; sleep 2; done
  curl -sf --noproxy '*' -m 3 -o /dev/null "http://$vip:${port:-80}/health" || die "$name is the primary, and IT Factory does not answer on $vip: on $name, cd /opt/it-factory && sudo bash scripts/check.sh"
  on "$ip" remote-check || echo "$name has the work. Look at the lines PROBLEM above when you have the time."   # 2.5e: a DNS name or a certificate to see to does not undo it
  echo "$name is the primary and holds $vip. This server follows it."
  echo "RESULT {\"primary\": \"$name\"}"
}

follow() {  # NAME IP MINE VIP: NAME takes changes now; this server copies its database and waits behind it for the moving address
  local name=$1 ip=$2 mine=$3 vip=$4
  rm -f "$REPL/role"
  { on "$ip" remote-primary-for "$mine"; get DB_PASSWORD; } | r_standby "$ip" > /dev/null   # 2.5e: its certificate too, which this server checks
  HA_JOIN=1 HA_PRIORITY=100 HA_PEERS="$ip" vip "$vip" > /dev/null
  on "$ip" remote-vip "$vip" 150 "$mine" > /dev/null
  hajson role "$name" primary
  hajson role "$(hajson whois "$mine")" replica
  give_list "$ip" || true
}

# 2.5e: the page of a server reads what its updater last said: the servers, who holds the moving address. Said again when another server changed it
forget() { docker compose exec -T app python -m itfactory forget-server "$1" > /dev/null 2>&1 || true; }   # NAME: removed on purpose, not missing (2.5f)

tell_page() { python3 /opt/it-factory/scripts/updater.py --hello > /dev/null 2>&1 || true; }

promoted() {  # 2.5e: standby.sh failover ends with it: the list says that this server takes changes, and that the one of before is not seen
  [ -s "$HAJSON" ] || return 0
  # shellcheck disable=SC2046  # one word for each address
  hajson promoted $(hostname -I)
  tell_page
}

job_end() {  # JOB: this server is not the primary any more: what it did goes to the one that is, whose page says it (2.5e)
  local job=${1:-} f ip mine
  f=${ITFACTORY_UPDATES:-/var/lib/it-factory-updates}/status/$job.json
  if ! [[ "$job" =~ ^[a-f0-9]{16}$ ]] || [ ! -s "$f" ] || ha3; then return 0; fi   # three servers: IT Factory runs here too, and tells it
  ip=$(hajson primary)
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}' || true)
  if [ -z "$ip" ] || [ "$ip" = "$mine" ]; then return 0; fi
  on "$ip" remote-job-end "$job" < "$f"
}

# ---------- 2.3b: three servers, each with PostgreSQL 18 under Patroni and a member of etcd (scenario 3)
HADIR=${HA_DIR:-/etc/it-factory/ha}              # root only, read by the containers as group 999: the CA, the certificate of
                                                   # this server, etcd.yml and patroni.yml (with the PostgreSQL passwords)
HAPUB=${HA_PUBLIC:-/etc/it-factory/ha-public}    # the CA certificate alone: IT Factory checks with it the PostgreSQL it reaches
IN=${HA_IN:-/etc/it-factory-ha}                  # HADIR as the containers see it
PGBIN=${HA_PGBIN:-/usr/lib/postgresql/18/bin}
PGDATA_HA=${HA_PGDATA:-/var/lib/postgresql/18/patroni}
PGRUN=${HA_PGRUN:-/var/run/postgresql}
ETCDDATA=${HA_ETCDDATA:-/var/lib/etcd/data}
PGLOCALE=${HA_LOCALE:-en_US.utf8}
PGGID=999                                        # the group postgres of the image (addons/patroni)
HAPORTS="2379 2380 5432 8008"                    # etcd for clients and between members, PostgreSQL, the REST API of Patroni
HA_OLD_PROFILES=""                               # Add two servers: what to go back to, if the move into Patroni fails
HA_OTHERS=()
ha3() { [[ ",$(get COMPOSE_PROFILES)," == *,ha3,* ]]; }
ha_mode() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1])).get("mode", ""))' "$HAJSON" 2> /dev/null || true; }  # patroni, external or empty
dc() { docker compose --profile ha3 "$@"; }      # whatever COMPOSE_PROFILES says yet
pg_exec() { dc exec -T pg "$@"; }                # a command in the container of PostgreSQL and Patroni here
etcd_exec() { dc exec -T etcd "$@"; }            # a command in the container of etcd here (ETCDCTL_* are set there)

ha_ca() {  # the CA of the servers and the PostgreSQL passwords, made once by the first server; each server keeps a copy
  install -d -m 750 -g "$PGGID" "$HADIR"
  install -d -m 755 "$HAPUB"
  if [ ! -s "$HADIR/ca.key" ]; then
    # The extensions in full: Python 3.13 (Patroni) and OpenSSL's strict checks refuse a CA without its key usage.
    printf '[req]\ndistinguished_name = dn\nx509_extensions = ca\nprompt = no\n[dn]\nCN = IT Factory servers\n[ca]\n%s\n%s\n%s\n%s\n' \
      'basicConstraints = critical, CA:TRUE, pathlen:0' 'keyUsage = critical, keyCertSign, cRLSign' 'subjectKeyIdentifier = hash' \
      'authorityKeyIdentifier = keyid:always' > "$HADIR/ca.cnf"
    (umask 077; openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 3650 -config "$HADIR/ca.cnf" \
      -keyout "$HADIR/ca.key" -out "$HADIR/ca.crt" 2> /dev/null) || die "openssl could not make the CA of the servers."
    rm -f "$HADIR/ca.cnf"
    chmod 644 "$HADIR/ca.crt"
  fi
  [ -s "$HADIR/passwords" ] || (umask 077; printf 'PG_SUPER=%s\nPG_REPL=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 24)" > "$HADIR/passwords")
}

ha_issue() {  # NAME IP DIR: server.crt and server.key of one server, for etcd, Patroni and PostgreSQL, as server and as client
  local name=$1 ip=$2 d=$3
  printf 'basicConstraints = critical, CA:FALSE\nkeyUsage = critical, digitalSignature\nextendedKeyUsage = serverAuth, clientAuth\nsubjectAltName = IP:%s, DNS:%s\nsubjectKeyIdentifier = hash\nauthorityKeyIdentifier = keyid, issuer\n' \
    "$ip" "$name" > "$d/ext.cnf"
  if ! (umask 077; openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/CN=$name" -keyout "$d/server.key" -out "$d/server.csr" 2> /dev/null) ||
     ! openssl x509 -req -in "$d/server.csr" -CA "$HADIR/ca.crt" -CAkey "$HADIR/ca.key" -set_serial "0x$(openssl rand -hex 16)" -days 3650 \
       -extfile "$d/ext.cnf" -out "$d/server.crt" 2> /dev/null; then
    die "openssl could not make the certificate of $name."
  fi
  rm -f "$d/server.csr" "$d/ext.cnf"
}

ha_etcd_conf() {  # NAME IP STATE MEMBERS...: etcd.yml of one server; MEMBERS are name=address, every member of etcd
  local name=$1 ip=$2 state=$3 m init=""
  shift 3
  for m in "$@"; do init="${init:+$init,}${m%%=*}=https://${m#*=}:2380"; done
  cat <<YML
# Written by IT Factory (scripts/ha.sh): the member of etcd on $name. etcd keeps, for Patroni, which PostgreSQL leads.
name: $name
data-dir: $ETCDDATA
listen-peer-urls: https://$ip:2380
listen-client-urls: https://$ip:2379
advertise-client-urls: https://$ip:2379
initial-advertise-peer-urls: https://$ip:2380
initial-cluster: $init
initial-cluster-state: $state
initial-cluster-token: it-factory
client-transport-security:
  cert-file: $IN/server.crt
  key-file: $IN/server.key
  trusted-ca-file: $IN/ca.crt
  client-cert-auth: true
peer-transport-security:
  cert-file: $IN/server.crt
  key-file: $IN/server.key
  trusted-ca-file: $IN/ca.crt
  client-cert-auth: true
YML
}

ha_patroni_conf() {  # NAME IP PRIORITY ADDRESS...: patroni.yml of one server; ADDRESS: every server (passwords from $HADIR/passwords)
  local name=$1 ip=$2 prio=$3 m hosts="" hba="" PG_SUPER="" PG_REPL=""
  shift 3
  # shellcheck source=/dev/null
  . "$HADIR/passwords"
  for m in "$@"; do
    hosts="${hosts:+$hosts,}$m:2379"
    hba="$hba
    - hostssl replication replicator $m/32 scram-sha-256
    - hostssl all postgres $m/32 scram-sha-256"
  done
  cat <<YML
# Written by IT Factory (scripts/ha.sh): PostgreSQL 18 on $name, under Patroni. The same on every server but for its name,
# its address and its priority; written again by Deployment and recovery when a server is added or removed.
scope: it-factory
namespace: /it-factory/
name: $name
log:
  level: INFO
restapi:
  listen: $ip:8008
  connect_address: $ip:8008
  certfile: $IN/server.crt
  keyfile: $IN/server.key
  cafile: $IN/ca.crt
  verify_client: required
ctl:
  certfile: $IN/server.crt
  keyfile: $IN/server.key
  cacert: $IN/ca.crt
etcd3:
  hosts: $hosts
  protocol: https
  cacert: $IN/ca.crt
  cert: $IN/server.crt
  key: $IN/server.key
bootstrap:
  dcs:
    ttl: 30
    loop_wait: 10
    retry_timeout: 10
    maximum_lag_on_failover: 1048576
    synchronous_mode: true
    postgresql:
      use_pg_rewind: true
      use_slots: true
      parameters:
        max_connections: 200
        password_encryption: scram-sha-256
        wal_level: replica
        hot_standby: "on"
        max_wal_senders: 10
        max_replication_slots: 10
        wal_keep_size: 1GB
        wal_log_hints: "on"
  initdb:
    - encoding: UTF8
    - locale: $PGLOCALE
    - data-checksums
postgresql:
  listen: $ip:5432
  connect_address: $ip:5432
  data_dir: $PGDATA_HA
  bin_dir: $PGBIN
  pgpass: $PGRUN/pgpass
  use_unix_socket: true
  basebackup:
    - checkpoint: fast   # 2.5e: a new replica is copied at once, not after the next checkpoint (minutes, while IT Factory is stopped)
  authentication:
    superuser:
      username: postgres
      password: "$PG_SUPER"
      sslmode: verify-ca
      sslrootcert: $IN/ca.crt
    replication:
      username: replicator
      password: "$PG_REPL"
      sslmode: verify-ca
      sslrootcert: $IN/ca.crt
  parameters:
    unix_socket_directories: $PGRUN
    ssl: "on"
    ssl_cert_file: $IN/server.crt
    ssl_key_file: $IN/server.key
    ssl_ca_file: $IN/ca.crt
  pg_hba:
    - local all all trust$hba
    - hostssl itfactory itfactory samenet scram-sha-256
tags:
  failover_priority: $prio
  nofailover: false
  noloadbalance: false
  clonefrom: false
  nosync: false
YML
}

ha_pack() {  # NAME IP PRIORITY STATE MEMBERS...: every file of one server in a new folder, whose path is printed
  local name=$1 ip=$2 prio=$3 state=$4 d m ips=()
  shift 4
  d=$(mktemp -d)
  ha_issue "$name" "$ip" "$d"
  for m in "$@"; do ips+=("${m#*=}"); done
  ha_etcd_conf "$name" "$ip" "$state" "$@" > "$d/etcd.yml"
  ha_patroni_conf "$name" "$ip" "$prio" "${ips[@]}" > "$d/patroni.yml"
  cp "$HADIR/ca.crt" "$HADIR/ca.key" "$HADIR/passwords" "$d/"
  echo "$d"
}

ha_install() {  # DIR: the files of this server in place; the containers read them as group 999, IT Factory the CA alone
  local d=$1 f
  install -d -m 750 -g "$PGGID" "$HADIR"
  install -d -m 755 "$HAPUB"
  install -m 644 "$d/ca.crt" "$HADIR/ca.crt"
  install -m 644 "$d/ca.crt" "$HAPUB/ca.crt"
  install -m 644 "$d/server.crt" "$HADIR/server.crt"
  install -m 600 "$d/ca.key" "$HADIR/ca.key"
  install -m 600 "$d/passwords" "$HADIR/passwords"
  for f in server.key etcd.yml patroni.yml; do install -m 640 -g "$PGGID" "$d/$f" "$HADIR/$f"; done
  chcon -R -t container_file_t "$HADIR" "$HAPUB" 2> /dev/null || true
}

send_ha() { tar -C "$2" -c . | base64 -w0 | on "$1" remote-ha-files "$1"; }  # IP DIR

ha_firewall() {  # IP...: these servers may reach etcd, PostgreSQL and Patroni here; nobody else (firewalld)
  local ip p
  systemctl is-active -q firewalld 2> /dev/null || { echo "firewalld does not run on $(hostname -s): nothing to open."; return 0; }
  for ip in "$@"; do
    for p in $HAPORTS; do firewall-cmd -q --permanent --add-rich-rule="rule family=ipv4 source address=$ip/32 port port=$p protocol=tcp accept" 2> /dev/null || true; done
  done
  firewall-cmd -q --reload
}

ha_unfirewall() {  # IP: that server may not reach them any more
  local p
  systemctl is-active -q firewalld 2> /dev/null || return 0
  for p in $HAPORTS; do firewall-cmd -q --permanent --remove-rich-rule="rule family=ipv4 source address=$1/32 port port=$p protocol=tcp accept" 2> /dev/null || true; done
  firewall-cmd -q --reload
}

ha_fresh() {  # PostgreSQL under Patroni and etcd start from empty volumes here; refused where PostgreSQL takes changes
  if [ "$(pg_exec psql -X -tA -U postgres -d postgres -c 'SELECT pg_is_in_recovery()' 2> /dev/null)" = f ]; then
    die "PostgreSQL takes changes on $(hostname -s): its volumes are kept. Make another server the primary first."
  fi
  dc rm -sf pg etcd > /dev/null 2>&1 || true
  docker volume rm -f it-factory_pg18 it-factory_etcd > /dev/null 2>&1 || true   # name: it-factory in docker-compose.yml
}

etcd_ok() {  # every member of etcd answers, within 3 minutes
  local _
  for _ in $(seq 1 60); do etcd_exec etcdctl endpoint health --cluster > /dev/null 2>&1 && return 0; sleep 3; done
  return 1
}

pl() { pg_exec patronictl list -f json 2> /dev/null; }   # the members, as Patroni says them (PATRONICTL_CONFIG_FILE is set)

pl_count() {  # STATE: how many members are in that state (running: the leader; streaming: the replicas)
  pl | python3 -c 'import json, sys; print(sum(1 for m in json.load(sys.stdin) if m.get("State") == sys.argv[1]))' "$1" 2> /dev/null || echo 0
}

pl_has() {  # NAME: Patroni still lists it. A stopped member stays in its list until its key in etcd ends (ttl, 30 s) (2.5f)
  pl | python3 -c 'import json, sys; sys.exit(0 if any(m.get("Member") == sys.argv[1] for m in json.load(sys.stdin)) else 1)' "$1" 2> /dev/null
}

pl_who() {  # ROLE: the member with that role (Leader, Sync Standby), or nothing
  pl | python3 -c 'import json, sys; print(next((m["Member"] for m in json.load(sys.stdin) if m.get("Role") == sys.argv[1]), ""))' "$1" 2> /dev/null || true
}

wait_leader() {  # NAME SECONDS: NAME leads, and runs
  local _
  for _ in $(seq 1 $(( $2 / 3 ))); do [ "$(pl_who Leader)" = "$1" ] && [ "$(pl_count running)" -ge 1 ] && return 0; sleep 3; done
  return 1
}

wait_streaming() {  # N SECONDS: N replicas stream from the leader
  local _
  for _ in $(seq 1 $(( $2 / 5 ))); do [ "$(pl_count streaming)" -ge "$1" ] && return 0; sleep 5; done
  return 1
}

up_ok() {  # SECONDS: IT Factory answers /health here (its database takes changes)
  local _ port
  port=$(get HTTP_PORT)
  for _ in $(seq 1 $(( $1 / 3 ))); do curl -sf --noproxy '*' -m 3 -o /dev/null "http://127.0.0.1:${port:-80}/health" && return 0; sleep 3; done
  return 1
}

move_in() {  # DUMP: the database of IT Factory into the PostgreSQL that leads here: its role, its database, the copy restored
  { printf '\\set pw %s\n' "$(get DB_PASSWORD)"
    echo "SELECT 'CREATE ROLE itfactory LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'itfactory') \\gexec"
    echo "ALTER ROLE itfactory LOGIN PASSWORD :'pw';"
    echo "GRANT pg_monitor TO itfactory;"
    echo "DROP DATABASE IF EXISTS itfactory WITH (FORCE);"
    echo "CREATE DATABASE itfactory OWNER itfactory;"
  } | pg_exec psql -X -q -U postgres -d postgres -v ON_ERROR_STOP=1 > /dev/null || return 1
  pg_exec pg_restore -U itfactory -d itfactory --no-owner --exit-on-error < "$1"
}

dsn() {  # ADDRESS...: the address of the database for IT Factory: every server; it takes the one that takes changes
  local ip q=""
  for ip in "$@"; do q="${q}host=$ip:5432&"; done
  echo "postgresql://itfactory:$(get DB_PASSWORD)@/itfactory?${q}target_session_attrs=read-write&sslmode=verify-ca&sslrootcert=/run/secrets/ha/ca.crt&connect_timeout=4&keepalives_idle=10&keepalives_interval=5&keepalives_count=3&tcp_user_timeout=20000"
}

profiles_ha3() {  # COMPOSE_PROFILES with ha3 and without builtin-db; ZTF only where its image is built
  local p out="" ztf
  ztf=$(get ZTF_IMAGE)
  for p in $(get COMPOSE_PROFILES | tr ',' ' '); do
    [ "$p" = builtin-db ] && continue
    if [ "$p" = ztf ] && ! docker image inspect "${ztf:-it-factory-ztf:2.1.1}" > /dev/null 2>&1; then
      echo "ZTF stays off on $(hostname -s): its image is not built there (sudo bash scripts/setup-ztf.sh)." >&2
      continue
    fi
    out="${out:+$out,}$p"
  done
  [[ ",$out," == *,ha3,* ]] || out="${out:+$out,}ha3"
  echo "$out"
}

switch_here() {  # ADDRESS...: IT Factory here uses PostgreSQL under Patroni; the database that came with it stays, stopped
  set_env DATABASE_URL "$(dsn "$@")"
  set_env COMPOSE_PROFILES "$(profiles_ha3)"
  docker compose up -d > /dev/null
}

back_one() {  # WHY: before IT Factory runs on Patroni, it goes back to its own database here, as it was
  local ip
  dc stop pg > /dev/null 2>&1 || true
  for ip in "${HA_OTHERS[@]}"; do on "$ip" remote-ha-stop > /dev/null 2>&1 || true; done
  set_env COMPOSE_PROFILES "$HA_OLD_PROFILES"
  unset_env DATABASE_URL
  docker compose up -d > /dev/null 2>&1 || true
  die "$1 IT Factory runs again on its own database here, as before: nothing was lost. The new servers keep their files: Add two servers again, or Remove them."
}

prio_of() {  # NAME: 3 for the first server of the list, 2 for the second, 1 for the third (Patroni takes over in that order)
  hajson members | tr ' ' '\n' | awk -F= -v n="$1" '$1 == n {print 4 - NR}'
}

ha_reconf() {  # the settings of Patroni on every server, for the servers there are now (pg_hba, etcd); Patroni reloads them
  local m name ip d mine ips
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  read -ra ips <<< "$(hajson ips)"
  for m in $(hajson members); do
    name=${m%%=*}
    ip=${m#*=}
    d=$(mktemp -d)
    ha_patroni_conf "$name" "$ip" "$(prio_of "$name")" "${ips[@]}" > "$d/patroni.yml"
    if [ "$ip" = "$mine" ]; then install -m 640 -g "$PGGID" "$d/patroni.yml" "$HADIR/patroni.yml"
    else base64 -w0 < "$d/patroni.yml" | on "$ip" remote-ha-conf || echo "$name did not answer: its settings change when it is back (Remove it, then add it again)."; fi
    rm -rf "$d"
  done
  for m in $(hajson members); do   # one by one: a server just removed (or down) does not stop the others from reloading
    pg_exec patronictl reload it-factory "${m%%=*}" --force > /dev/null 2>&1 || echo "${m%%=*} did not reload its settings now: Patroni reads them when it starts again."
  done
}

switch_all() {  # IT Factory on every server uses the servers there are now; this one last (its page answers again in seconds)
  local ip mine ips
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  read -ra ips <<< "$(hajson ips)"
  for ip in "${ips[@]}"; do [ "$ip" = "$mine" ] || on "$ip" remote-ha-switch "${ips[@]}" > /dev/null || echo "$ip did not answer: IT Factory there keeps its address of the database."; done
  switch_here "${ips[@]}"
}

vip_all() {  # the moving address with every server: this one keeps its priority, the others 100 then 50
  local ip mine n=0 others=() peers=() vip x
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  for ip in $(hajson ips); do [ "$ip" = "$mine" ] || others+=("$ip"); done
  # 2.5e: IT Factory has just started again here (switch_all), so another server may hold the address by now: this one waits behind it then
  if ! held "$vip" && ping -c 1 -W 1 "$vip" > /dev/null 2>&1; then HA_JOIN=1 HA_PEERS="${others[*]}" vip "$vip" > /dev/null
  else HA_PEERS="${others[*]}" vip "$vip" > /dev/null; fi
  for ip in "${others[@]}"; do
    n=$((n + 1))
    peers=("$mine")
    for x in "${others[@]}"; do [ "$x" = "$ip" ] || peers+=("$x"); done
    on "$ip" remote-vip "$vip" "$(( n == 1 ? 100 : 50 ))" "${peers[@]}" > /dev/null || echo "$ip did not join the moving address."
  done
}

add_two() {  # IP NAME SITE FP IP NAME SITE FP: two servers; the three run PostgreSQL under Patroni, and etcd (scenario 3)
  need_root
  local ip2=$1 n2=$2 s2=$3 fp2=$4 ip3=$5 n3=$6 s3=$7 fp3=$8 vip mine me pw pw2 d dump x
  if ! { is_v4 "$ip2" && is_name "$n2" && is_site "$s2" && is_fp "$fp2" && is_v4 "$ip3" && is_name "$n3" && is_site "$s3" && is_fp "$fp3"; }; then
    die "Give an address, a name, a site and the fingerprint read in the page, for each of the two servers."
  fi
  [ "$ip2" != "$ip3" ] && [ "$n2" != "$n3" ] || die "The two servers need an address and a name each."
  [ -s "$KEY" ] || die "Make the servers' key first: Deployment and recovery, The servers' SSH key."
  me_init
  ! ha3 || die "This server runs Patroni already."
  [[ ",$(get COMPOSE_PROFILES)," == *,builtin-db,* ]] && [ -z "$(get DATABASE_URL)" ] || die "Add two servers moves the database that comes with IT Factory, and this one uses another PostgreSQL."
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  me=$(hajson whois "$mine")
  for x in $(hajson members); do  # this server alone, or with the two of an earlier try that went back (still "joining")
    case "${x%%=*}" in
      "$me") ;;
      "$n2" | "$n3") [ "$(hajson get "${x%%=*}" | awk '{print $2}')" = joining ] || die "Add two servers starts from one server. With two, remove the replica first." ;;
      *) die "Add two servers starts from one server. With two, remove the replica first." ;;
    esac
  done
  [ "$ip2" != "$mine" ] && [ "$ip3" != "$mine" ] && [ "$n2" != "$me" ] && [ "$n3" != "$me" ] || die "$me ($mine) is this server: give two other servers."
  pw=$(secret pw "password of $HUSER")
  if [ -f "$SECRETS/${HA_JOB:-none}.pw2" ]; then pw2=$(secret pw2 "password of $HUSER on $n3"); else pw2=$pw; fi
  steps "Checks the host keys of $n2 and $n3" "Adds the servers' SSH key to both, turns password sign-in off" "Checks both servers, installs Docker and IT Factory there" \
        "Makes the certificates and the settings of the three" "Builds PostgreSQL with Patroni and etcd on the three" "Opens the ports between the three" \
        "Starts etcd on the three" "Stops IT Factory here and saves its database (everyone signs in again)" "Starts PostgreSQL with Patroni here, with the database" \
        "Copies the database to $n2 and $n3" "Starts IT Factory on the three, on Patroni" "Joins the moving address" "Checks it"
  step 1 "Checks the host keys of $n2 and $n3"
  pin "$ip2" "$fp2"
  pin "$ip3" "$fp3"
  step 2 "Adds the servers' SSH key to both, turns password sign-in off"
  bootstrap "$ip2" "$pw"
  bootstrap "$ip3" "$pw2"
  pw=""
  pw2=""
  for x in "$ip2" "$ip3"; do
    on "$x" remote-harden
    on "$x" remote-ping > /dev/null || die "The key does not open $x any more: look at /etc/ssh/sshd_config.d/00-it-factory.conf on its console."
  done
  step 3 "Checks both servers, installs Docker and IT Factory there"
  for x in "$ip2" "$ip3"; do
    on "$x" remote-checks "$vip" ha3
    on "$x" remote-docker
    send_code "$x"
    send_secrets "$x"
  done
  hajson add "$n2" "$ip2" "$s2" joining
  hajson add "$n3" "$ip3" "$s3" joining
  step 4 "Makes the certificates and the settings of the three"
  ha_ca
  d=$(ha_pack "$me" "$mine" 3 new "$me=$mine" "$n2=$ip2" "$n3=$ip3")
  ha_install "$d"
  rm -rf "$d"
  set_env HA_IP "$mine"
  d=$(ha_pack "$n2" "$ip2" 2 new "$me=$mine" "$n2=$ip2" "$n3=$ip3")
  send_ha "$ip2" "$d"
  rm -rf "$d"
  d=$(ha_pack "$n3" "$ip3" 1 new "$me=$mine" "$n2=$ip2" "$n3=$ip3")
  send_ha "$ip3" "$d"
  rm -rf "$d"
  step 5 "Builds PostgreSQL with Patroni and etcd on the three"
  dc build -q pg etcd > /dev/null || die "PostgreSQL with Patroni was not built here: see sudo docker compose --profile ha3 build pg. IT Factory was not stopped."
  on "$ip2" remote-ha-build
  on "$ip3" remote-ha-build
  ha_fresh
  on "$ip2" remote-ha-fresh
  on "$ip3" remote-ha-fresh
  step 6 "Opens the ports between the three"
  ha_firewall "$ip2" "$ip3"
  on "$ip2" remote-firewall "$mine" "$ip3"
  on "$ip3" remote-firewall "$mine" "$ip2"
  step 7 "Starts etcd on the three"
  dc up -d etcd > /dev/null
  on "$ip2" remote-etcd-up
  on "$ip3" remote-etcd-up
  etcd_ok || die "etcd does not answer on the three servers: Maintenance, Logs, every server. IT Factory was not stopped."
  step 8 "Stops IT Factory here and saves its database (everyone signs in again)"
  HA_OLD_PROFILES=$(get COMPOSE_PROFILES)
  HA_OTHERS=("$ip2" "$ip3")
  docker compose stop app flows ztf > /dev/null 2>&1 || true
  dump=$(bash scripts/backup.sh 2> /dev/null | sed -n 's/^Saved: \(.*\) ([0-9]* bytes)$/\1/p')
  [ -s "$dump" ] || back_one "The copy of the database failed."
  docker compose stop db > /dev/null
  step 9 "Starts PostgreSQL with Patroni here, with the database"
  dc up -d pg > /dev/null || back_one "PostgreSQL with Patroni did not start here."
  wait_leader "$me" 300 || back_one "Patroni did not lead here within 5 minutes."
  move_in "$dump" > /dev/null || back_one "The database could not be put into Patroni."
  step 10 "Copies the database to $n2 and $n3"
  on "$ip2" remote-pg-up
  on "$ip3" remote-pg-up
  wait_streaming 2 900 || back_one "$n2 and $n3 did not copy the database within 15 minutes."
  step 11 "Starts IT Factory on the three, on Patroni"
  switch_here "$mine" "$ip2" "$ip3"
  up_ok 180 || back_one "IT Factory did not answer on Patroni."
  hajson mode patroni
  hajson role "$n2" replica
  hajson role "$n3" replica
  sync_list
  on "$ip2" remote-ha-switch "$mine" "$ip2" "$ip3" > /dev/null || echo "IT Factory did not start on $n2: see Maintenance, Logs."
  on "$ip3" remote-ha-switch "$mine" "$ip2" "$ip3" > /dev/null || echo "IT Factory did not start on $n3: see Maintenance, Logs."
  step 12 "Joins the moving address"
  vip_all
  step 13 "Checks it"
  on "$ip2" remote-check || true
  on "$ip3" remote-check || true
  # Restore to any minute: a new database (Patroni's), the same bucket; its backups before stay 30 days
  if [ -s "$PITR_REPO" ]; then bash scripts/pitr.sh after-move || echo "Restore to any minute did not take the new database: Maintenance, Restore to any minute, Turn it on again."; fi
  echo "The three servers run PostgreSQL under Patroni (leader $me, synchronous standby $(pl_who "Sync Standby")). The database that came with IT Factory stays here, stopped, in the volume it-factory_db18."
  echo "RESULT {\"added\": [\"$n2\", \"$n3\"], \"mode\": \"patroni\"}"
}

add_ha3() {  # IP NAME SITE FINGERPRINT: a server joins the others (after one was removed): a member of etcd, then a Patroni replica
  local ip=$1 name=$2 site=$3 fp=$4 vip mine d x
  me_init
  [ "$(hajson count)" -lt 3 ] || die "There are three servers already."
  [ "$(hajson get "$name")" = "" ] || die "A server is called $name already."
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  steps "Checks the host key of $ip" "Adds the servers' SSH key, turns password sign-in off" "Checks the server, installs Docker and IT Factory there" \
        "Makes its certificate and its settings" "Builds PostgreSQL with Patroni and etcd there" "Opens the ports" "Joins etcd" "Tells the others" \
        "Copies the database" "Starts IT Factory there" "Joins the moving address" "Checks it"
  step 1 "Checks the host key of $ip"
  pin "$ip" "$fp"
  step 2 "Adds the servers' SSH key, turns password sign-in off"
  bootstrap "$ip"
  on "$ip" remote-harden
  on "$ip" remote-ping > /dev/null || die "The key does not open $ip any more: look at /etc/ssh/sshd_config.d/00-it-factory.conf on its console."
  step 3 "Checks the server, installs Docker and IT Factory there"
  on "$ip" remote-checks "$vip" ha3
  on "$ip" remote-docker
  send_code "$ip"
  send_secrets "$ip"
  step 4 "Makes its certificate and its settings"
  hajson add "$name" "$ip" "$site" joining
  # shellcheck disable=SC2046  # the members, one word each
  d=$(ha_pack "$name" "$ip" "$(prio_of "$name")" existing $(hajson members))
  send_ha "$ip" "$d"
  rm -rf "$d"
  step 5 "Builds PostgreSQL with Patroni and etcd there"
  on "$ip" remote-ha-build
  on "$ip" remote-ha-fresh
  step 6 "Opens the ports"
  for x in $(hajson ips); do
    [ "$x" = "$ip" ] && continue
    if [ "$x" = "$mine" ]; then ha_firewall "$ip"; else on "$x" remote-firewall "$ip" > /dev/null; fi
  done
  # shellcheck disable=SC2046
  on "$ip" remote-firewall $(hajson ips | tr ' ' '\n' | grep -vx "$ip")
  step 7 "Joins etcd"
  etcd_exec etcdctl member add "$name" --peer-urls="https://$ip:2380" > /dev/null || die "etcd did not take $name as a member."
  on "$ip" remote-etcd-up
  if ! etcd_ok; then   # a member that never starts would leave etcd one failure from stopping: it goes out again
    x=$(etcd_exec etcdctl member list 2> /dev/null | awk -F', ' -v n="$name" '$3 == n {print $1}')
    [ -z "$x" ] || etcd_exec etcdctl member remove "$x" > /dev/null 2>&1 || true
    on "$ip" remote-ha-stop > /dev/null 2>&1 || true
    die "etcd does not answer with $name, so it was taken out of etcd again: Maintenance, Logs, every server."
  fi
  step 8 "Tells the others"
  ha_reconf
  step 9 "Copies the database"
  on "$ip" remote-pg-up
  wait_streaming "$(( $(hajson count) - 1 ))" 900 || die "$name did not copy the database within 15 minutes: Maintenance, Logs, every server."
  step 10 "Starts IT Factory there"
  hajson role "$name" replica
  sync_list
  switch_all
  step 11 "Joins the moving address"
  vip_all
  step 12 "Checks it"
  on "$ip" remote-check || true
  pitr_join "$ip"
  echo "$name runs PostgreSQL under Patroni with the others."
  echo "RESULT {\"added\": \"$name\", \"mode\": \"patroni\"}"
}

remove_ha3() {  # NAME: a server leaves; the others go on. Its VM and its files are kept.
  local name=$1 got ip role vip mine id
  got=$(hajson get "$name")
  [ -n "$got" ] || die "There is no server called $name."
  read -r ip role <<< "$got"
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  [ "$ip" != "$mine" ] || die "$name holds the moving address and runs this page: on $name, sudo systemctl stop keepalived sends the address to another server, then remove $name from there."
  [ "$(pl_who Leader)" != "$name" ] || die "PostgreSQL leads on $name now: make another server the primary first."
  steps "Stops $name, which leaves the moving address" "Takes it out of etcd" "Tells the others" "The moving address without it" "Takes the servers' key off it" "Checks it"
  step 1 "Stops $name, which leaves the moving address"
  # 2.5e: all of it before the others change: IT Factory starts again on each of them, and the address went to the server that was leaving
  if on "$ip" remote-ha-stop; then on "$ip" remote-leave || true
  else echo "$name did not answer: it is taken out here only. When it comes back, stop IT Factory on it: sudo bash /opt/it-factory/scripts/ha.sh remote-leave"; fi
  step 2 "Takes it out of etcd"
  id=$(etcd_exec etcdctl member list 2> /dev/null | awk -F', ' -v n="$name" '$3 == n {print $1}')
  if [ -n "$id" ]; then etcd_exec etcdctl member remove "$id" > /dev/null || die "etcd did not let $name go: see sudo docker compose exec etcd etcdctl member list."; fi
  hajson drop "$name"
  step 3 "Tells the others"
  ha_reconf
  switch_all
  sync_list
  step 4 "The moving address without it"
  vip_all
  ha_unfirewall "$ip"
  for x in $(hajson ips); do [ "$x" = "$mine" ] || on "$x" remote-unfirewall "$ip" > /dev/null || true; done
  step 5 "Takes the servers' key off it"
  on "$ip" remote-unkey > /dev/null 2>&1 || echo "The key could not be taken off $ip: it did not answer."
  ssh-keygen -R "$ip" -f "$KNOWN" > /dev/null 2>&1 || true
  rm -f "$KNOWN.old"
  step 6 "Checks it"
  for _ in $(seq 1 45); do pl_has "$name" || break; sleep 1; done   # 2.5f: removed once Patroni has forgotten it too
  if pl_has "$name"; then echo "Patroni still lists $name: it goes from the list by itself within a minute."; fi
  forget "$name"
  if [ "$(hajson count)" -lt 3 ]; then echo "$(hajson count) servers left: etcd goes on only while every one of them answers. Add one soon, on another site."; fi
  echo "RESULT {\"removed\": \"$name\"}"
}

primary_ha3() {  # NAME: PostgreSQL leads from NAME now; Patroni hands over without losing a change
  local name=$1 cur sync
  [ -n "$(hajson get "$name")" ] || die "There is no server called $name."
  cur=$(pl_who Leader)
  sync=$(pl_who "Sync Standby")
  [ -n "$cur" ] || die "Patroni has no leader now: see sudo docker compose exec pg patronictl list."
  [ "$cur" != "$name" ] || die "PostgreSQL leads on $name already."
  [ "$name" = "$sync" ] || die "Only the synchronous standby has every change now: $sync. Make $sync the primary, or wait until $name is the synchronous standby."
  steps "Checks $name" "Hands over to $name" "Checks with /health"
  step 1 "Checks $name"
  step 2 "Hands over to $name"
  pg_exec patronictl switchover it-factory --leader "$cur" --candidate "$name" --force > /dev/null || die "Patroni did not hand over: see sudo docker compose exec pg patronictl list."
  wait_leader "$name" 120 || die "$name does not lead after 2 minutes: see sudo docker compose exec pg patronictl list."
  step 3 "Checks with /health"
  up_ok 90 || die "IT Factory does not answer /health: see Maintenance, Logs."
  echo "PostgreSQL leads on $name; $cur follows it. IT Factory on every server found it by itself."
  echo "RESULT {\"primary\": \"$name\", \"mode\": \"patroni\"}"
}

# ---------- 2.5f: the failover drill: this IT Factory loses the server whose database takes changes, on purpose, at a quiet time.
# How long until it answers again, and is anything lost? The database gets a mark five times a second until the loss (itfactory/drill.py).

answers() { curl -sf --noproxy '*' -m 2 -o /dev/null "http://$1:$2/health"; }   # ADDRESS PORT: IT Factory answers, and its database takes changes
app_once() { docker compose run --rm -T --no-deps app "$@"; }   # a command of IT Factory in a container of its own: it goes on when the others stop
ms() { date +%s%3N; }

lose() {  # every container of IT Factory here stops at once, as when its VM is lost: nothing is closed properly, and Docker does not start them again
  local ids
  # not "docker compose kill app": it takes the containers of "docker compose run app" too, and the one that writes the marks must see the loss
  ids=$(docker ps -q --filter label=com.docker.compose.project=it-factory --filter label=com.docker.compose.oneoff=False)
  [ -n "$ids" ] || { echo "No container of IT Factory runs on $(hostname -s)."; return 1; }
  # shellcheck disable=SC2086  # one word for each container
  docker kill $ids > /dev/null
}

drill() {
  need_root
  local vip port mine lost next ip there here lag marks t0 took acked found gone back="" up="" _
  vip=$(get ITFACTORY_VIP)
  port=$(get HTTP_PORT)
  port=${port:-80}
  [ "$(ha_mode)" != external ] || die "The servers use your PostgreSQL: its failover is yours to try."
  held "$vip" || die "Run it on the server that holds $vip."
  mine=$(where "$vip" | awk '{print $2}')
  if ha3; then
    lost=$(pl_who Leader) next=$(pl_who "Sync Standby")
    if [ -z "$lost" ] || [ -z "$next" ]; then die "Patroni has no leader or no synchronous standby now: see sudo docker compose exec pg patronictl list."; fi
  else
    lost=$(hajson whois "$mine") next=$(hajson replicas)
    [ -n "$next" ] || die "The drill needs a second server."
  fi
  ip=$(hajson get "$next" | awk '{print $1}')
  steps "Checks $next" "Writes a mark in the database, five times a second" "Stops $lost at once, as if it were lost" "$next takes over" "Looks for the last mark on $next" \
        "Brings $lost back, as a replica" "Checks every server"
  step 1 "Checks $next"
  if ! ha3; then
    here=$(git -c safe.directory='*' rev-parse HEAD)
    there=$(on "$ip" remote-commit)
    [ "$here" = "$there" ] || die "$next runs another version of IT Factory ($there): update it first. Nothing was stopped."
    lag=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT coalesce(max(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)),-1)::bigint FROM pg_stat_replication" 2>/dev/null || echo -1)
    if [ "${lag:--1}" -lt 0 ] || [ "$lag" -gt 1048576 ]; then die "$next does not follow closely now (lag $lag bytes): wait, then try again. Nothing was stopped."; fi
  fi
  answers "$vip" "$port" || die "IT Factory does not answer on $vip now. Nothing was stopped."
  step 2 "Writes a mark in the database, five times a second"
  marks=$(mktemp)
  app_once drill-marks > "$marks" 2> /dev/null &
  for _ in $(seq 1 30); do grep -q '^MARKS' "$marks" && break; sleep 1; done
  if ! grep -q '^MARKS' "$marks"; then rm -f "$marks"; die "The marks could not be written: Maintenance, Logs. Nothing was stopped."; fi
  sleep 3
  step 3 "Stops $lost at once, as if it were lost"
  t0=$(ms)
  if ! ha3 || [ "$(hajson get "$lost" | awk '{print $1}')" = "$mine" ]; then lose; else on "$(hajson get "$lost" | awk '{print $1}')" remote-drill-lose; fi
  step 4 "$next takes over"
  if ! ha3; then on "$ip" remote-promote > /dev/null & up=$!; fi   # with two servers someone gives this command: sudo bash scripts/standby.sh failover
  for _ in $(seq 1 20); do answers "$vip" "$port" || break; sleep 0.5; done      # it is noticed
  took=""
  for _ in $(seq 1 600); do if answers "$vip" "$port"; then took=$(( ($(ms) - t0 + 500) / 1000 )); break; fi; sleep 0.5; done
  if [ -z "$took" ]; then
    drill_back "$lost" "$next" "$ip" "$mine" "$vip" || true
    rm -f "$marks"
    die "$next did not take over within 5 minutes. $lost was started again: look at Maintenance, Logs on both."
  fi
  echo "IT Factory answers again after $took seconds."
  step 5 "Looks for the last mark on $next"
  wait_for_last "$marks"
  acked=$(sed -n 's/^LAST //p' "$marks" | tail -1)
  rm -f "$marks"
  if ha3; then found=$(app_once drill-mark --wait 60 2> /dev/null | sed -n 's/^MARK //p' | tail -1); else found=$(on "$ip" remote-drill-mark | sed -n 's/^MARK //p' | tail -1); fi
  if ! [[ "${acked:-}" =~ ^[0-9]+$ ]] || ! [[ "${found:-}" =~ ^-?[0-9]+$ ]]; then gone=-1; else gone=$(( acked > found ? acked - found : 0 )); fi
  if [ "$gone" = 0 ]; then echo "Nothing was lost: the last change $lost accepted is on $next (mark $acked)."
  elif [ "$gone" -gt 0 ]; then echo "The last $gone marks of $acked were lost: what $lost accepted in its last $(awk -v n="$gone" 'BEGIN { printf "%.1f", n / 5 }') seconds."
  else echo "The marks could not be compared."; fi
  step 6 "Brings $lost back, as a replica"
  [ -z "$up" ] || wait "$up" || true   # the failover on NEXT is done with its checks: nothing else changes its containers meanwhile
  drill_back "$lost" "$next" "$ip" "$mine" "$vip" || back="$lost is not back as a replica yet: look at it in Deployment and recovery."
  step 7 "Checks every server"
  if ha3; then up_ok 90 || back="IT Factory does not answer on $(hajson whois "$mine") yet."; else on "$ip" remote-check || true; fi
  [ -z "$back" ] || echo "$back"
  echo "RESULT {\"drill\": {\"at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\", \"lost\": \"$lost\", \"next\": \"$next\", \"seconds\": $took, \"marks\": ${acked:-0}, \"gone\": $gone, \"servers\": $(hajson count), \"note\": \"$back\"}}"
}

wait_for_last() {  # FILE: the marks end by themselves once the database is gone
  local _
  for _ in $(seq 1 60); do grep -q '^LAST' "$1" && return 0; sleep 1; done
  return 0
}

drill_back() {  # LOST NEXT IP MINE VIP: the server that was stopped comes back behind the one that took over
  local lost=$1 next=$2 ip=$3 mine=$4 vip=$5 there
  if ha3; then
    there=$(hajson get "$lost" | awk '{print $1}')
    if [ "$there" = "$mine" ]; then docker compose up -d > /dev/null; else on "$there" remote-drill-back > /dev/null; fi
    wait_streaming "$(( $(hajson count) - 1 ))" 300
    return
  fi
  # two servers: never two that take changes. Where NEXT did not take over, this one goes on as it was.
  if [ "$(on "$ip" remote-in-recovery 2> /dev/null | tail -1)" = t ]; then
    docker compose up -d > /dev/null
    return 1
  fi
  for _ in $(seq 1 30); do held "$vip" || break; sleep 2; done
  docker compose up -d db > /dev/null 2>&1 || true   # its files are there; the copy of NEXT takes their place
  follow "$next" "$ip" "$mine" "$vip"
}

# ---------- three servers, on the other servers (it-factory-ha, through sudo)
r_ha_files() {  # IP: the files of this server, one base64 tar on standard input, from the server that adds it
  local ip=$1 t f
  is_v4 "$ip" || die "Not an address."
  t=$(mktemp -d)
  base64 -d | tar -x -C "$t" --no-same-owner
  for f in ca.crt ca.key passwords server.crt server.key etcd.yml patroni.yml; do [ -s "$t/$f" ] || { rm -rf "$t"; die "$f is missing."; }; done
  ha_install "$t"
  rm -rf "$t"
  cd /opt/it-factory
  set_env HA_IP "$ip"
  echo "The certificate and the settings of etcd and Patroni are on $(hostname -s), root only."
}

r_ha_conf() {  # the settings of Patroni of this server, base64 on standard input (the servers changed)
  local t
  t=$(mktemp)
  base64 -d > "$t"
  grep -qx 'scope: it-factory' "$t" || { rm -f "$t"; die "Not the settings of Patroni."; }
  install -m 640 -g "$PGGID" "$t" "$HADIR/patroni.yml"
  rm -f "$t"
}

r_ha_build() {
  cd /opt/it-factory
  dc build -q pg etcd > /dev/null
  docker compose build -q > /dev/null 2>&1 || true
  bash scripts/install-updater.sh > /dev/null 2>&1 || true
  echo "PostgreSQL with Patroni, etcd and IT Factory are built on $(hostname -s)."
}

r_firewall() {  # IP...: these servers may reach etcd, PostgreSQL and Patroni here
  local x
  [ $# -ge 1 ] && [ $# -le 3 ] || die "Give the addresses of the other servers."
  for x in "$@"; do is_v4 "$x" || die "Not an address."; done
  ha_firewall "$@"
}

r_unfirewall() { is_v4 "${1:-}" || die "Not an address."; ha_unfirewall "$1"; }

r_etcd_up() { cd /opt/it-factory; dc up -d etcd > /dev/null; echo "etcd runs on $(hostname -s)."; }

r_pg_up() { cd /opt/it-factory; dc up -d pg > /dev/null; echo "PostgreSQL with Patroni starts on $(hostname -s): it copies the database from the leader."; }

r_ha_switch() {  # IP...: IT Factory here uses PostgreSQL under Patroni on these servers
  local x
  [ $# -ge 1 ] && [ $# -le 3 ] || die "Give the addresses of the servers."
  for x in "$@"; do is_v4 "$x" || die "Not an address."; done
  cd /opt/it-factory
  switch_here "$@"
  echo "IT Factory on $(hostname -s) uses PostgreSQL under Patroni."
}

r_ha_fresh() { cd /opt/it-factory; ha_fresh; echo "PostgreSQL and etcd start from empty volumes on $(hostname -s)."; }

# ---------- 2.3b: every server on your own PostgreSQL (Maintenance, Database, Move everything, with several servers).
# The page checks the new database first and gives its address as a one-shot file. IT Factory stops on every server for
# the copy (a minute or two, everyone signs in again); the databases that came with the servers stop, their volumes kept.
to_external() {
  need_root
  local dsn ips ip mine x
  dsn=$(secret dsn "address of the new database")
  [[ "$dsn" =~ ^postgresql(\+psycopg)?://[^[:space:]]+$ ]] || die "Not the address of a PostgreSQL database."
  me_init
  [ "$(hajson count)" -ge 2 ] || die "With one server, use Move everything in Maintenance, Database."
  [ "$(ha_mode)" != external ] || die "The servers use your PostgreSQL already."
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  read -ra ips <<< "$(hajson ips)"
  steps "Checks that every server reaches the new database" "Stops IT Factory on every server (everyone signs in again)" \
        "Copies everything into the new database, and compares" "Every server uses the new database" \
        "Stops the databases of the servers, starts IT Factory" "Checks it"
  step 1 "Checks that every server reaches the new database"
  # Before anything stops: the page checked it from this server only, and pg_hba.conf often lets in one address.
  printf '%s\n' "$dsn" | docker compose run --rm -T --no-deps app use-database --check > /dev/null ||
    die "$(hostname -s) does not reach the new database. Nothing was changed."
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] && continue
    printf '%s\n' "$dsn" | on "$ip" remote-external-check || die "$(hajson whois "$ip") ($ip) does not reach the new database: its pg_hba.conf and its firewall must let every server in. Nothing was changed."
  done
  step 2 "Stops IT Factory on every server (everyone signs in again)"
  docker compose stop app flows ztf > /dev/null 2>&1 || true
  apps stop
  step 3 "Copies everything into the new database, and compares"
  # shellcheck disable=SC2016  # for the shell in the container: the address goes on standard input, never on a command line
  if ! printf '%s\n' "$dsn" | docker compose run --rm -T --no-deps --entrypoint sh app -c 'IFS= read -r TARGET_DATABASE_URL; export TARGET_DATABASE_URL; exec python -m itfactory copy-database'; then
    docker compose up -d > /dev/null 2>&1 || true
    apps start
    die "The copy did not end well: every server goes on with its database, as before. Nothing was changed."
  fi
  step 4 "Every server uses the new database"
  local left=()
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] && continue
    if ! printf '%s\n' "$dsn" | on "$ip" remote-external-use; then
      left+=("$ip")
      echo "$(hajson whois "$ip") ($ip) did not answer: it is left out, and cannot change anything (its database has no majority any more). When it is back, remove it in Deployment and recovery."
    fi
  done
  use_external "$dsn" || die "IT Factory here could not take the new database, and the other servers have it. Maintenance, Logs."
  step 5 "Stops the databases of the servers, starts IT Factory"
  for ip in "${ips[@]}"; do
    [ "$ip" = "$mine" ] || [[ " ${left[*]} " == *" $ip "* ]] && continue
    on "$ip" remote-external-start "${ips[@]}" > /dev/null || echo "$(hajson whois "$ip") ($ip) did not start IT Factory on the new database: Maintenance, Logs."
  done
  external_start "${ips[@]}"
  hajson mode external
  for x in $(hajson members); do hajson role "${x%%=*}" app; done
  sync_list
  step 6 "Checks it"
  up_ok 180 || die "IT Factory does not answer here on the new database: Maintenance, Logs."
  echo "Every server uses your PostgreSQL now. The databases that came with them are stopped; their volumes stay until you remove them."
  echo "scripts/backup.sh copies only those databases, so its timer is off: back up your PostgreSQL server. The S3 exports go on."
  echo 'RESULT {"mode": "external"}'
}

use_external() {  # DSN: IT Factory here uses that database from its next start (sealed in its data folder, and in .env)
  local dsn=$1 p out=""
  printf '%s\n' "$dsn" | docker compose run --rm -T --no-deps app use-database > /dev/null || return 1
  set_env DATABASE_URL "$dsn"
  for p in $(get COMPOSE_PROFILES | tr ',' ' '); do case "$p" in builtin-db | ha3 | promoted) ;; *) out="${out:+$out,}$p" ;; esac; done
  set_env COMPOSE_PROFILES "$out"
}

external_start() {  # IP...: the databases that came with this server stop (volumes kept), the replication and Patroni's ports too
  local x ovr=/etc/it-factory/compose-replication.yml cur
  dc stop pg etcd > /dev/null 2>&1 || true
  docker compose --profile builtin-db stop db > /dev/null 2>&1 || true
  cur=$(get COMPOSE_FILE)
  if [ -n "$cur" ]; then set_env COMPOSE_FILE "$(tr ':' '\n' <<< "$cur" | grep -vxF "$ovr" | paste -sd: -)"; fi
  rm -f "$ovr" "$REPL/role" /etc/it-factory/standby.conf
  systemctl disable --now it-factory-standby.timer it-factory-backup.timer > /dev/null 2>&1 || true
  bash scripts/pitr.sh remote-pitr-off > /dev/null 2>&1 || true   # its timer and the bucket's keys go; the bucket stays
  for x in "$@"; do ha_unfirewall "$x"; done
  docker compose up -d > /dev/null
}

r_external_check() { local dsn; IFS= read -r dsn; cd /opt/it-factory; printf '%s\n' "$dsn" | docker compose run --rm -T --no-deps app use-database --check > /dev/null; }

r_external_use() { local dsn; IFS= read -r dsn; cd /opt/it-factory; use_external "$dsn" || die "IT Factory on $(hostname -s) could not take the new database."; echo "IT Factory on $(hostname -s) takes the new database at its next start."; }

r_external_start() {
  local x
  for x in "$@"; do is_v4 "$x" || die "Not an address."; done
  cd /opt/it-factory
  external_start "$@"
  echo "IT Factory on $(hostname -s) runs on the new database; the one that came with it is stopped."
}

# ---------- 2.3b: updates one server at a time. The updater brings a new version to this server first (backup, the
# migrations, its checks), then runs update-one for each other server; going back to the version before does the same.
list_others() {  # the other servers, "NAME ADDRESS" a line (none when this server is alone)
  local vip mine
  [ -s "$HAJSON" ] || return 0
  vip=$(get ITFACTORY_VIP)
  [ -n "$vip" ] || return 0
  mine=$(where "$vip" | awk '{print $2}')
  python3 - "$HAJSON" "$mine" << 'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for x in d.get("servers", []) + d.get("readonly", []):  # 2.4b: the read-only servers get each new version too
    if x.get("ip") and x["ip"] != sys.argv[2] and x.get("role") != "joining":
        print(x["name"], x["ip"])
PY
}

update_one() {  # IP VERSION: the code of this server (VERSION) there, built and started; back to its own code if it fails
  local ip=$1 ver=$2 prev name
  is_v4 "$ip" && [[ "$ver" =~ ^[0-9]+\.[0-9]+[a-z]?$ ]] || die "Not an address or a version."
  name=$(hajson whois "$ip")
  name=${name:-$ip}
  prev=$(on "$ip" remote-commit 2> /dev/null) || die "$name did not answer: it keeps its version. Later, on this server: sudo bash scripts/ha.sh update-one $ip $ver"
  send_code "$ip" > /dev/null || die "$name did not take the code of $ver: it keeps its version."
  if on "$ip" remote-build > /dev/null && on "$ip" remote-up "$ver"; then
    return 0
  fi
  { send_code "$ip" "$prev" && on "$ip" remote-build && on "$ip" remote-up ""; } > /dev/null 2>&1 || true
  die "$name did not start $ver, so it went back to its own version (the database has the tables of $ver, which it reads)."
}

r_up() {  # VERSION: IT Factory here starts with the new images where it runs (a standby stays stopped), and says VERSION
  local ver=${1:-} _ said
  [ -z "$ver" ] || [[ "$ver" =~ ^[0-9]+\.[0-9]+[a-z]?$ ]] || die "Not a version."
  cd /opt/it-factory
  if [ "$(get ITFACTORY_READONLY)" = 1 ]; then  # 2.4b: a read-only server starts locked with the new version, and asks again
    docker compose up -d > /dev/null
    [ -n "$ver" ] || return 0
    for _ in $(seq 1 60); do
      said=$(curl -sk --noproxy '*' -m 3 "https://127.0.0.1:$(get HTTPS_PORT)/health" 2> /dev/null || true)
      if grep -Eq "\"version\": ?\"$ver\"" <<< "$said"; then echo "IT Factory $ver answers on the read-only server $(hostname -s); it asks for its keys again."; return 0; fi
      sleep 3
    done
    die "IT Factory $ver does not answer /health on $(hostname -s)."
  fi
  if [ "$(cat "$REPL/role" 2> /dev/null)" = standby ] || [ "$(grep -E '^ROLE=' /etc/it-factory/standby.conf 2> /dev/null | cut -d= -f2)" = receiver ]; then
    echo "$(hostname -s) is a standby: IT Factory stays stopped there until a failover, ${ver:-its version} ready."
    return 0
  fi
  docker compose up -d > /dev/null
  [ -n "$ver" ] || return 0
  for _ in $(seq 1 60); do
    said=$(curl -s --noproxy '*' -m 3 "http://127.0.0.1:$(get HTTP_PORT)/health" 2> /dev/null || true)
    if grep -Eq "\"version\": ?\"$ver\"" <<< "$said"; then echo "IT Factory $ver answers on $(hostname -s)."; return 0; fi
    sleep 3
  done
  die "IT Factory $ver does not answer /health on $(hostname -s)."
}

apps() {  # stop|start: IT Factory (app, flows, ztf) on the other servers, while restore.sh replaces the database of all three
  local ip mine
  [[ "${1:-}" =~ ^(stop|start)$ ]] || die "Say stop or start."
  ha3 || return 0
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  for ip in $(hajson ips); do
    [ "$ip" = "$mine" ] && continue
    on "$ip" remote-app "$1" || echo "$ip did not answer: IT Factory there is as it was. On it: cd /opt/it-factory && sudo docker compose $([ "$1" = stop ] && echo 'stop app flows ztf' || echo 'up -d')"
  done
}

r_app() {  # stop|start: IT Factory here
  [[ "${1:-}" =~ ^(stop|start)$ ]] || die "Say stop or start."
  cd /opt/it-factory
  if [ "$1" = stop ]; then docker compose stop app flows ztf > /dev/null 2>&1 || true; else docker compose up -d > /dev/null; fi
  echo "IT Factory: $1 on $(hostname -s)."
}

r_ha_stop() { cd /opt/it-factory; dc stop pg etcd > /dev/null 2>&1 || true; echo "PostgreSQL and etcd are stopped on $(hostname -s)."; }

servers() { if [ -s "$HAJSON" ]; then hajson list; else echo "One server, this one. Deployment and recovery adds others."; fi; }

# ---------- on the other servers, as root through sudo (it-factory-ha)
free_disk() {  # the first disk with nothing on it and nothing mounted, other than the disk of /
  local root d
  root=$(lsblk -no PKNAME "$(findmnt -no SOURCE /)" 2>/dev/null | head -1)
  for d in $(lsblk -dno NAME,TYPE | awk '$2 == "disk" {print $1}'); do
    [ "$d" = "$root" ] && continue
    [ -z "$(lsblk -no FSTYPE,MOUNTPOINT "/dev/$d" | tr -d ' \n')" ] && { echo "$d"; return 0; }
  done
  return 0
}

r_harden() {
  local f=/etc/ssh/sshd_config.d/00-it-factory.conf
  printf '# Written by IT Factory (Deployment and recovery): sign-in with keys only. The Prism console still takes the password.\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n' > "$f.new"
  chmod 600 "$f.new"
  mv -f "$f.new" "$f"
  if ! sshd -t; then rm -f "$f"; die "sshd refused the change: password sign-in stays on."; fi
  systemctl reload sshd
  echo "Password sign-in is off on $(hostname -s)."
}

# shellcheck disable=SC2015  # say always succeeds: A && say ok || say no is one line per check
r_checks() {  # VIP [ha3]: what a new server must have, said line by line (ha3: the ports of etcd, PostgreSQL and Patroni too)
  local vip=$1 bad=0 n mem used="" ports="443 5432 5514" ro=""
  is_v4 "$vip" || die "Not an address."
  case "${2:-}" in "") ;; ha3) ports="$ports 2379 2380 8008";; readonly) ro=1; ports="80 443";; *) die "Not a kind of server.";; esac
  say() { echo "CHECK $1 $2"; [ "$1" = ok ] || bad=1; }
  # shellcheck source=/dev/null
  . /etc/os-release
  [[ "${ID:-}" == rocky && "${VERSION_ID%%.*}" == 10 ]] && say ok "$PRETTY_NAME" || say no "Rocky Linux 10 is needed, this is ${PRETTY_NAME:-unknown}"
  n=$(nproc); [ "$n" -ge 4 ] && say ok "$n vCPU" || say no "$n vCPU: 4 are needed"
  mem=$(awk '/MemTotal/ {print int($2 / 1048576 + 0.5)}' /proc/meminfo); [ "$mem" -ge 15 ] && say ok "$mem GB of memory" || say no "$mem GB of memory: 16 are needed"
  if mountpoint -q /data || [ -n "$(free_disk)" ]; then say ok "a disk for /data"; else say no "no empty second disk for /data"; fi
  if [ -z "$ro" ]; then
    [[ "$(ip -4 route get "$vip" 2>/dev/null)" != *" via "* ]] && say ok "same subnet as $vip" || say no "$vip is not in the subnet of this server: Keepalived needs it there"
  else  # 2.4b: a read-only server, any subnet; layer 1: no swap and no core dump, so that a key in memory never reaches a disk
    ip -4 route get "$vip" > /dev/null 2>&1 && say ok "it reaches $vip" || say no "no route to $vip, the moving address of the primary"
    swapoff -a 2> /dev/null || true
    sed -i -E '/^[^#].*[[:space:]]swap[[:space:]]/s/^/#/' /etc/fstab
    if [ -e /usr/lib/systemd/zram-generator.conf ] || [ -e /etc/systemd/zram-generator.conf ]; then : > /etc/systemd/zram-generator.conf; fi
    [ -z "$(swapon --show --noheadings 2> /dev/null)" ] && say ok "no swap (turned off, and kept off at the next start)" || say no "swap is still on"
    printf 'kernel.core_pattern=|/bin/false\nfs.suid_dumpable=0\n' > /etc/sysctl.d/90-it-factory-ro.conf
    sysctl -q -p /etc/sysctl.d/90-it-factory-ro.conf > /dev/null 2>&1 || true
    install -d -m 755 /etc/systemd/coredump.conf.d
    printf '[Coredump]\nStorage=none\nProcessSizeMax=0\n' > /etc/systemd/coredump.conf.d/it-factory.conf
    printf '* hard core 0\n' > /etc/security/limits.d/90-it-factory-ro.conf
    [ "$(sysctl -n kernel.core_pattern)" = "|/bin/false" ] && say ok "core dumps off" || say no "core dumps are still on"
  fi
  chronyc tracking > /dev/null 2>&1 && say ok "time in step (chrony)" || say no "chrony does not run: the time of the servers must be in step"
  for p in $ports; do if grep -q . <<< "$(ss -Hltn "sport = :$p" 2>/dev/null)"; then used="$used $p"; fi; done
  [ -z "$used" ] && say ok "ports ${ports// /, } free" || say no "ports in use:$used"
  dnf -q repolist > /dev/null 2>&1 && say ok "dnf reaches its repositories" || say no "dnf reaches no repository: check the lab mirror"
  [ "$bad" = 0 ] || die "This server is not ready (above). Nothing was installed on it."
}

r_docker() {  # DEPLOYMENT.md step 1, without questions: /data, then Docker in /data/docker, SELinux on
  local d
  if ! mountpoint -q /data; then
    d=$(free_disk)
    [ -n "$d" ] || die "No empty second disk for /data."
    mkfs.xfs -q -L data "/dev/$d"
    grep -q 'LABEL=data' /etc/fstab || echo 'LABEL=data /data xfs defaults,noatime,nofail 0 0' >> /etc/fstab
    mkdir -p /data
    systemctl daemon-reload
    mount /data
  fi
  mkdir -p /data/docker /etc/docker /etc/systemd/system/docker.service.d
  [ -s /etc/docker/daemon.json ] || printf '{\n  "data-root": "/data/docker",\n  "selinux-enabled": true\n}\n' > /etc/docker/daemon.json
  printf '[Unit]\nRequiresMountsFor=/data\n' > /etc/systemd/system/docker.service.d/it-factory-data.conf
  if ! command -v docker > /dev/null; then
    dnf install -y -q kernel-modules-extra iptables-nft git openssh-clients dnf-plugins-core openssl policycoreutils-python-utils keepalived
    dnf remove -y -q podman runc > /dev/null 2>&1 || true
    dnf config-manager --add-repo https://download.docker.com/linux/rocky/docker-ce.repo
    dnf install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi
  grep -q '^/data/docker = /var/lib/docker' <<< "$(semanage fcontext -l -C)" || semanage fcontext -a -e /var/lib/docker /data/docker
  restorecon -R /data/docker
  systemctl daemon-reload
  systemctl enable -q --now docker
  [ "$(docker info --format '{{.DockerRootDir}}')" = /data/docker ] || die "Docker does not keep its files in /data/docker."
  echo "Docker runs on $(hostname -s), in /data/docker."
}

r_code() {  # COMMIT [ORIGIN]: the code from the bundle on standard input, at the same commit as the primary
  local commit=$1 origin=${2:-} b
  [[ "$commit" =~ ^[0-9a-f]{40}$ ]] || die "Not a commit."
  [[ -z "$origin" || "$origin" =~ ^(git@|https://|ssh://)[A-Za-z0-9@:/._~-]+$ ]] || die "Not the address of a Git project."
  b=$(mktemp --suffix=.bundle)
  cat > "$b"
  if [ -d /opt/it-factory/.git ]; then
    git -C /opt/it-factory -c safe.directory='*' fetch -q --tags "$b" '+refs/heads/*:refs/remotes/bundle/*'
  else
    git -c safe.directory='*' clone -q --no-checkout "$b" /opt/it-factory
  fi
  git -C /opt/it-factory -c safe.directory='*' checkout -q -f -B main "$commit"
  if [ -n "$origin" ]; then
    git -C /opt/it-factory remote set-url origin "$origin" 2> /dev/null || git -C /opt/it-factory remote add origin "$origin"
  elif [[ "$(git -C /opt/it-factory config --get remote.origin.url)" == *.bundle ]]; then
    git -C /opt/it-factory remote remove origin   # the file it was cloned from just above
  fi
  rm -f "$b"
  # 2.5e: the copy of this script that the sudo rule names goes with the code: after an update, the servers speak the same words
  install -m 755 -o root -g root /opt/it-factory/scripts/ha.sh "$REMOTE.new"
  mv -f "$REMOTE.new" "$REMOTE"
  echo "IT Factory is in /opt/it-factory on $(hostname -s), at ${commit:0:7}."
}

r_secrets() {  # the files sent by the primary, as one tar on standard input, each put in its place, root only
  local t f kept
  t=$(mktemp -d)
  base64 -d | tar -x -C "$t" --no-same-owner
  install -d -m 700 /etc/it-factory "$SSHDIR"
  install -d -m 755 /etc/it-factory/addons
  install -m 400 -o 10001 -g 10001 "$t/master.key" /etc/it-factory/master.key
  if [ -s "$t/vault.key" ]; then install -d -m 700 -o 10001 -g 10001 /etc/it-factory/vault; install -m 400 -o 10001 -g 10001 "$t/vault.key" /etc/it-factory/vault/vault.key; fi
  install -m 600 "$t/env" /opt/it-factory/.env
  install -m 600 "$t/vip.conf" "$SECRET"
  install -m 644 "$t/update-signers" /etc/it-factory/update-signers
  install -m 600 "$t/servers-key" "$KEY"
  install -m 644 "$t/servers-key.pub" "$KEY.pub"
  install -m 644 "$t/known_hosts" "$KNOWN"
  rm -rf "$t"
  cd /opt/it-factory
  set_env ITFACTORY_COPY_NAME "$(hostname -s)"   # its own name among the copies of IT Factory
  # 2.5f: what only the server that sent them has: files of Compose (replica.sh and pitr.sh write those of this server, then list them),
  # and the image of PostgreSQL with pgBackRest (pitr.sh builds it here once this server has joined)
  kept=""
  while IFS= read -r f; do [ -f "$f" ] && kept="$kept${kept:+:}$f"; done < <(get COMPOSE_FILE | tr ':' '\n')
  [ -z "$(get COMPOSE_FILE)" ] || set_env COMPOSE_FILE "${kept:-docker-compose.yml}"
  if [ "$(get POSTGRES_IMAGE)" = it-factory-pg:local ] && ! docker image inspect it-factory-pg:local > /dev/null 2>&1; then set_env POSTGRES_IMAGE "$(pg_base)"; fi
  echo "The master key and the settings of IT Factory are on $(hostname -s), root only."
}

r_standby() {  # A: three lines on standard input: the certificate of A (base64), the replication password, the database password
  local a=$1 crt pw dbpw
  is_v4 "$a" || die "Not an address."
  IFS= read -r crt
  IFS= read -r pw
  IFS= read -r dbpw
  install -d -m 755 "$REPL"
  base64 -d <<< "$crt" > "$REPL/primary.crt"
  rm -f "$REPL/role"   # 2.5e: an old primary too, added again after a failover: the other server has the work, and asked for this
  cd /opt/it-factory
  REPLICA_A=$a REPLICA_PW=$pw REPLICA_DBPW=$dbpw REPLICA_YES=yes bash scripts/replica.sh standby
}

r_build() {  # the images, so that a failover starts at once; the updater, so that this server can run the next ops
  cd /opt/it-factory
  # 2.5e: on a standby IT Factory waits in the profile "promoted" (replica.sh), which is off until a failover: named here, or nothing is built
  docker compose --profile promoted build -q > /dev/null
  docker image inspect "$(x=$(get ITFACTORY_IMAGE); echo "${x:-it-factory:local}")" > /dev/null 2>&1 || die "The image of IT Factory was not built on $(hostname -s): cd /opt/it-factory && sudo docker compose --profile promoted build"
  bash scripts/install-updater.sh > /dev/null || echo "The updater is installed, but no key may sign updates yet."
  echo "The images of IT Factory and of its add-ons are built on $(hostname -s); they start at a failover."
}

r_vip() {  # VIP PRIORITY PEER [PEER]: join the moving address (2.3b: three servers, two peers)
  local vip=$1 prio=$2 p
  shift 2
  is_v4 "$vip" && [[ "$prio" =~ ^[0-9]{1,3}$ ]] && [ $# -ge 1 ] && [ $# -le 2 ] || die "Not an address or a priority."
  for p in "$@"; do is_v4 "$p" || die "Not an address or a priority."; done
  cd /opt/it-factory
  HA_JOIN=1 HA_PRIORITY=$prio HA_PEERS="$*" vip "$vip"
}

r_check() {
  cd /opt/it-factory
  bash scripts/check.sh
}

r_promote() {  # the planned switchover, on the replica: its database takes changes, its IT Factory starts
  cd /opt/it-factory
  STANDBY_YES=yes bash scripts/standby.sh failover > /dev/null
  echo "$(hostname -s) is the primary."
}

r_in_recovery() { cd /opt/it-factory; docker compose exec -T db psql -U itfactory -d itfactory -Atc 'SELECT pg_is_in_recovery()'; }   # t: it follows, f: it takes changes

r_drill_lose() { cd /opt/it-factory; lose; echo "$(hostname -s) is stopped, as if it were lost."; }
r_drill_back() { cd /opt/it-factory; docker compose up -d > /dev/null; echo "$(hostname -s) starts again."; }
r_drill_mark() {  # the mark found here, once IT Factory runs here
  cd /opt/it-factory
  up_ok 120 || true
  app_once drill-mark --wait 60
}

r_job_end() {  # JOB: what the server that was the primary did, on standard input, for the page of this one (2.5e)
  local d=${ITFACTORY_UPDATES:-/var/lib/it-factory-updates}/status
  [[ "${1:-}" =~ ^[a-f0-9]{16}$ ]] || die "Not a job."
  [ -d "$d" ] || return 0
  head -c 1000000 | python3 -c 'import json, sys; d = json.load(sys.stdin); assert d["id"] == sys.argv[1]; json.dump(d, sys.stdout)' "$1" > "$d/.$1.part"
  chmod 644 "$d/.$1.part"
  mv -f "$d/.$1.part" "$d/$1.json"
}

r_primary_for() {  # B: after a switchover, this server sends its changes to B (the old primary); gives its certificate and the replication password
  local b=$1 me pwf
  is_v4 "$b" || die "Not an address."
  cd /opt/it-factory
  me=$(where "$b" | awk '{print $2}')
  pwf=$(mktemp)
  REPLICA_B=$b REPLICA_A=$me REPLICA_PWFILE=$pwf bash scripts/replica.sh primary > /dev/null
  base64 -w0 < "$REPL/server.crt"
  echo
  cat "$pwf"
  rm -f "$pwf"
}

r_park() {  # 2.5f: this server comes back behind the one that took its work: IT Factory stops here, and its own database, the older one, is kept in a file
  local said file _
  cd /opt/it-factory
  docker compose stop app flows ztf > /dev/null 2>&1 || true
  docker compose up -d db > /dev/null 2>&1 || true   # after a drill that stopped halfway, nothing runs here
  for _ in $(seq 1 30); do [ -n "$(r_in_recovery 2> /dev/null)" ] && break; sleep 2; done
  case "$(r_in_recovery 2> /dev/null)" in
    f)
      if said=$(KEEP=1000 bash scripts/backup.sh 2>&1); then
        file=$(sed -n 's/^Saved: \(.*\) ([0-9]* bytes)$/\1/p' <<< "$said" | tail -1)
        mv "$file" "${file/it-factory-/aside-}"   # a name of its own: the daily backup keeps the last 14 of its own names
        echo "IT Factory is stopped on $(hostname -s). Its database of before is kept there in ${file/it-factory-/aside-}."
      else
        echo "IT Factory is stopped on $(hostname -s). Its database of before could not be kept in a file: $(tail -1 <<< "$said")"
      fi;;
    t) echo "IT Factory is stopped on $(hostname -s). Its database follows another one already: nothing to keep.";;
    *) echo "IT Factory is stopped on $(hostname -s). Its database of before does not start: nothing to keep.";;
  esac
}
r_leave() {
  systemctl disable -q --now keepalived 2> /dev/null || true
  if [ -d /opt/it-factory ]; then
    cd /opt/it-factory
    if [ -s "$PITR_REPO" ]; then bash scripts/pitr.sh remote-pitr-leave > /dev/null 2>&1 || true; fi   # 2.5f: the keys of the bucket and the nightly backup go with it
    docker compose down > /dev/null 2>&1 || true
  fi
  echo "$(hostname -s) left IT Factory: its containers are stopped, its files kept."
}

r_unkey() {  # last: the key and the sudo rule go; after this, IT Factory cannot reach this server any more
  local home
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  [ -n "$home" ] && [ -f "$home/.ssh/authorized_keys" ] && sed -i '/ it-factory-servers$/d' "$home/.ssh/authorized_keys"
  rm -f /etc/sudoers.d/it-factory "$KEY" "$KEY.pub" "$REMOTE"
  echo "The servers' key is off $(hostname -s). Password sign-in stays off there. To add it again: on its console, sudo rm -f /etc/ssh/sshd_config.d/00-it-factory.conf && sudo systemctl reload sshd"
}

r_addkey() {  # PUBLIC KEY: a new servers' key next to the old one (Make a new key)
  local k=$1 home
  [[ "$k" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+\ it-factory-servers$ ]] || die "Not the public part of the servers' key."
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  grep -qxF "$k" "$home/.ssh/authorized_keys" || printf '%s\n' "$k" >> "$home/.ssh/authorized_keys"
}

r_dropkey() {  # PUBLIC KEY: the old servers' key goes, once the new one works
  local k=$1 home
  [[ "$k" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+\ it-factory-servers$ ]] || die "Not the public part of the servers' key."
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  grep -vxF "$k" "$home/.ssh/authorized_keys" > "$home/.ssh/authorized_keys.new" || true
  chown "$HUSER:" "$home/.ssh/authorized_keys.new"
  chmod 600 "$home/.ssh/authorized_keys.new"
  mv -f "$home/.ssh/authorized_keys.new" "$home/.ssh/authorized_keys"
}

r_key() {  # the private servers' key on standard input, root only, so that this server reaches the others after a failover
  install -d -m 700 "$SSHDIR"
  (umask 077; cat > "$KEY.new")
  ssh-keygen -y -f "$KEY.new" > "$KEY.new.pub" 2> /dev/null || { rm -f "$KEY.new" "$KEY.new.pub"; die "Not an SSH private key."; }
  sed -i 's/$/ it-factory-servers/' "$KEY.new.pub"
  chmod 644 "$KEY.new.pub"
  mv -f "$KEY.new" "$KEY"
  mv -f "$KEY.new.pub" "$KEY.pub"   # 2.5e: its public part too, that this server gives to a new one when it is the primary
}

r_known() {  # the host keys of the servers, on standard input, as the primary trusts them (2.5e)
  local t
  install -d -m 700 "$SSHDIR"
  t=$(mktemp "$SSHDIR/known.XXXXXX")
  head -c 100000 > "$t"
  if grep -qvE '^[0-9.]+ ssh-ed25519 [A-Za-z0-9+/=]+$' "$t"; then rm -f "$t"; die "Not a list of host keys."; fi
  chmod 644 "$t"
  mv -f "$t" "$KNOWN"
}

# 2.3b: Maintenance, Logs, every server (scripts/logs.py --all): the zip of another server, made there, on standard output.
logs_of() {  # IP SINCE
  is_v4 "$1" || die "Not an address."
  [[ "$2" =~ ^(1h|24h|7d)$ ]] || die "The period is 1h, 24h or 7d."
  [ -s "$KEY" ] || die "This server has no servers' key: make it in Maintenance, Deployment and recovery."
  on "$1" remote-logs "$2" < /dev/null
}

r_logs() {  # SINCE: the zip of the logs of this server, on standard output; secrets masked here, before they leave
  [[ "$1" =~ ^(1h|24h|7d)$ ]] || die "The period is 1h, 24h or 7d."
  [ -f scripts/logs.py ] || die "$(hostname -s) has no scripts/logs.py: it runs a version of IT Factory before 2.3b."
  exec python3 scripts/logs.py --since "$1" --stdout
}

r_list() {  # the list of servers, on standard input, kept here
  install -d -m 700 /etc/it-factory
  python3 -c 'import json, sys; json.dump(json.load(sys.stdin), sys.stdout)' > "$HAJSON.new" && chmod 644 "$HAJSON.new" && mv -f "$HAJSON.new" "$HAJSON"
  tell_page
}

[ "${HA_LIB:-}" = 1 ] && return 0  # sourced by the tests: the functions only
# 2.5e: where it stopped, when a command fails (set -e): some say nothing. The updater puts it after the reason it shows
set -E
trap '[ "$BASH_SUBSHELL" -gt 0 ] || echo "STOPPED $(hostname -s), scripts/ha.sh, line $LINENO" >&2' ERR
case "${1:-}" in
  vip) vip "${2:-}";;
  conf) shift; conf "$@";;
  status) status;;
  vip-off) vip_off;;
  servers) servers;;
  hostkey) hostkey "${2:-}";;
  key-install) key_install;;
  check-key) check_key;;
  add) add "${2:-}" "${3:-}" "${4:-}" "${5:-}";;
  add-two) add_two "${2:-}" "${3:-}" "${4:-}" "${5:-}" "${6:-}" "${7:-}" "${8:-}" "${9:-}";;
  remove) remove "${2:-}";;
  readonly-add) readonly_add "${2:-}" "${3:-}" "${4:-}" "${5:-}" "${6:-}" "${7:-}";;
  readonly-remove) readonly_remove "${2:-}";;
  remote-ro-identity) r_ro_identity "${2:-}" "${3:-}" "${4:-}";;
  remote-ro-ca) r_ro_ca;;
  remote-ro-settings) r_ro_settings "${2:-}" "${3:-}";;
  remote-ro-standby) r_ro_standby "${2:-}" "${3:-}";;
  remote-ro-up) r_ro_up;;
  remote-vault-key) r_vault_key;;
  primary) primary "${2:-}";;
  remote-ping) echo "ok $(hostname -s), $(sed -n 's/^PRETTY_NAME="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' /etc/os-release)";;
  remote-harden) r_harden;;
  remote-checks) r_checks "${2:-}" "${3:-}";;
  remote-docker) r_docker;;
  remote-code) r_code "${2:-}" "${3:-}";;
  remote-secrets) r_secrets;;
  remote-standby) r_standby "${2:-}";;
  remote-build) r_build;;
  remote-vip) shift; r_vip "$@";;
  remote-check) r_check;;
  remote-commit) git -C /opt/it-factory -c safe.directory='*' rev-parse HEAD;;
  remote-promote) r_promote;;
  remote-in-recovery) r_in_recovery;;
  promoted) promoted;;
  drill) drill;;
  remote-drill-lose) r_drill_lose;;
  remote-drill-back) r_drill_back;;
  remote-drill-mark) r_drill_mark;;
  rejoin) rejoin "${2:-}";;
  remote-park) r_park;;
  job-end) job_end "${2:-}";;
  remote-job-end) r_job_end "${2:-}";;
  remote-primary-for) r_primary_for "${2:-}";;
  remote-leave) r_leave;;
  remote-unkey) r_unkey;;
  remote-addkey) r_addkey "${2:-}";;
  remote-dropkey) r_dropkey "${2:-}";;
  remote-key) r_key;;
  remote-list) r_list;;
  remote-known) r_known;;
  logs-of) logs_of "${2:-}" "${3:-}";;
  remote-ha-files) r_ha_files "${2:-}";;
  remote-ha-conf) r_ha_conf;;
  remote-ha-build) r_ha_build;;
  remote-firewall) shift; r_firewall "$@";;
  remote-unfirewall) r_unfirewall "${2:-}";;
  remote-etcd-up) r_etcd_up;;
  remote-pg-up) r_pg_up;;
  remote-ha-switch) shift; r_ha_switch "$@";;
  remote-ha-stop) r_ha_stop;;
  remote-ha-fresh) r_ha_fresh;;
  apps) apps "${2:-}";;
  others) list_others;;
  to-external) to_external;;
  # 2.5f: Restore to any minute (scripts/pitr.sh), from the page, and on the other servers
  pitr-on | pitr-off | pitr-backup | pitr-restore | pitr-keep | pitr-switch | pitr-drop) op=$1; shift; exec bash scripts/pitr.sh "${op#pitr-}" "$@";;
  remote-pitr-setup | remote-pitr-backup | remote-pitr-flush | remote-pitr-off) exec bash scripts/pitr.sh "$@";;
  remote-external-check) r_external_check;;
  remote-external-use) r_external_use;;
  remote-external-start) shift; r_external_start "$@";;
  update-one) update_one "${2:-}" "${3:-}";;
  remote-up) r_up "${2:-}";;
  remote-app) r_app "${2:-}";;
  remote-logs) r_logs "${2:-}";;
  *) sed -n '2,11p' "$0"; exit 1;;
esac
