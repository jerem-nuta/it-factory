#!/usr/bin/env bash
# 2.3: the servers of IT Factory. Run as root on an IT Factory server, in its folder.
#   sudo bash scripts/ha.sh vip 10.68.40.70     the moving address of IT Factory on this server (Keepalived), even when it is the only one
#   sudo bash scripts/ha.sh status              who holds the moving address, and what Keepalived says
#   sudo bash scripts/ha.sh vip-off             take the moving address off this server (the name must point to the server again)
#   sudo bash scripts/ha.sh servers             2.3b: the servers of IT Factory, as Deployment and recovery shows them
# 2.3b: Maintenance, Deployment and recovery runs these through the updater (scripts/updater.py, a fixed list):
#   hostkey IP, key-install, check-key, add IP NAME SITE FINGERPRINT, remove NAME, primary NAME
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
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }
set_env() { if grep -qE "^$1=" .env; then sed -i "s#^$1=.*#$1=$2#" .env; else echo "$1=$2" >> .env; fi; }
held() { [ -n "$(ip -o -4 addr show to "$1" 2>/dev/null)" ]; }   # this server holds ADDRESS now
is_v4() { [[ "$1" =~ ^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})$ ]] && for o in "${BASH_REMATCH[@]:1}"; do [ "$o" -le 255 ] || return 1; done; }

# The interface, the address and the prefix that reach ADDRESS from this server: "dev src prefix".
where() {
  local dev src pfx
  dev=$(ip -4 route get "$1" 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')
  src=$(ip -4 route get "$1" 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
  [ -n "$dev" ] && [ -n "$src" ] || return 1
  pfx=$(ip -o -4 addr show dev "$dev" | awk -v s="$src" '$4 ~ "^"s"/" {split($4, a, "/"); print a[2]}' | head -1)
  echo "$dev $src ${pfx:-24}"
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
  if [ "${HA_JOIN:-}" != 1 ] && ! held "$vip" && ping -c 1 -W 1 "$vip" >/dev/null 2>&1; then
    die "$vip answers on the network already. Choose a free address of the subnet of $src."
  fi
  command -v keepalived >/dev/null || dnf -y -q install keepalived || die "Keepalived could not be installed: check the lab mirror (dnf repolist)."
  # shellcheck source=/dev/null
  if [ -f "$SECRET" ]; then . "$SECRET"; fi
  pass=${VIP_PASS:-$(head -c 6 /dev/urandom | od -An -tx1 | tr -d ' \n')}
  port=$(get HTTP_PORT); port=${port:-80}
  prio=${want_prio:-${VIP_PRIORITY:-150}}
  if [ "$want_peers" = unset ]; then peers=${VIP_PEERS:-}; else peers=$want_peers; fi
  (umask 077; printf 'VIP=%s\nVIP_PASS=%s\nVIP_PRIORITY=%s\nVIP_PEERS="%s"\nVIP_VRID=%s\n' "$vip" "$pass" "$prio" "$peers" "${VIP_VRID:-}" > "$SECRET")
  check_script
  # shellcheck disable=SC2086
  (umask 077; conf "$vip" "$pfx" "$dev" "$src" "$prio" "$pass" "$port" $peers > "$CONF")
  keepalived -t -f "$CONF" >/dev/null 2>&1 || die "Keepalived refused $CONF: keepalived -t -f $CONF"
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

# An op of it-factory-ha on another server, with a key (the servers' key by default). Each word is quoted for the other side.
on_key() {
  local k=$1 ip=$2
  shift 2
  ssh -i "$k" "${SSHO[@]}" -o BatchMode=yes "$HUSER@$ip" "sudo -n $REMOTE $(printf '%q ' "$@")"
}
on() { on_key "$KEY" "$@"; }

# The servers: init NAME IP SITE | add NAME IP SITE ROLE | role NAME ROLE | drop NAME | get NAME | others | count | list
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
elif op == "others":
    print(" ".join(x["ip"] for x in sv if x["ip"] != a[0]))
elif op == "count":
    print(len(sv))
elif op == "list":
    for x in sv:
        print(f'{x["name"]:12} {x["ip"]:15} {x["role"]:9} {x.get("site", "")}')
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
}

# The list goes to every other server too, so that whichever server is the primary later has it.
sync_list() {
  local ip mine
  mine=$(where "$(get ITFACTORY_VIP)" | awk '{print $2}')
  for ip in $(hajson others "$mine"); do on "$ip" remote-list < "$HAJSON" >/dev/null 2>&1 || echo "Could not give the list of servers to $ip (not reachable now)."; done
}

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
bootstrap() {
  local ip=$1 pw ask b64 script
  pw=$(secret pw "password of $HUSER")
  ask=$(mktemp)
  chmod 700 "$ask"
  # shellcheck disable=SC2016  # the helper prints $HA_PW when ssh asks, so the password is never on a command line
  printf '#!/bin/sh\nprintf "%%s\\n" "$HA_PW"\n' > "$ask"
  # shellcheck disable=SC2016  # the command runs on the other server
  if ! HA_PW="$pw" SSH_ASKPASS="$ask" SSH_ASKPASS_REQUIRE=force DISPLAY=none setsid -w ssh "${SSHO[@]}" -o PubkeyAuthentication=no \
      -o PreferredAuthentications=password,keyboard-interactive -o NumberOfPasswordPrompts=1 "$HUSER@$ip" \
      'umask 077; mkdir -p ~/.ssh; k=$(cat); touch ~/.ssh/authorized_keys; grep -qxF "$k" ~/.ssh/authorized_keys || printf "%s\n" "$k" >> ~/.ssh/authorized_keys' < "$KEY.pub"; then
    rm -f "$ask"
    die "$ip refused $HUSER with this password, or does not allow password sign-in. Nothing was changed there."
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

send_code() {  # the same code as this server, at the same commit, from a bundle: the new server needs no access to GitLab
  local ip=$1 b origin
  b=$(mktemp --suffix=.bundle)
  git -c safe.directory='*' bundle create "$b" --all 2> /dev/null
  origin=$(git -c safe.directory='*' config --get remote.origin.url || true)
  on "$ip" remote-code "$(git -c safe.directory='*' rev-parse HEAD)" "$origin" < "$b"
  rm -f "$b"
}

send_secrets() {  # the master key, .env, the moving address, the signers of updates and the servers' key, root only there
  local ip=$1 t
  t=$(mktemp -d)
  cp /etc/it-factory/master.key "$t/master.key"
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

add() {  # IP NAME SITE FINGERPRINT: a second server, a streaming replica with its add-ons ready (scenario 2)
  need_root
  local ip=$1 name=$2 site=$3 fp=$4 vip mine
  if ! { is_v4 "$ip" && is_name "$name" && is_site "$site" && is_fp "$fp"; }; then die "Give an address, a name, a site and the fingerprint read in the page."; fi
  [ -s "$KEY" ] || die "Make the servers' key first: Deployment and recovery, The servers' SSH key."
  me_init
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
  on "$ip" remote-check
  hajson role "$name" replica
  sync_list
  echo "$name ($ip) is a streaming replica. Failover: Make it the primary, or on it: sudo bash scripts/standby.sh failover"
  echo "RESULT {\"added\": \"$name\"}"
}

remove() {  # NAME: a replica leaves; it keeps its files, its VM is not deleted
  need_root
  local name=$1 got ip role vip mine
  is_name "$name" || die "Not a name."
  got=$(hajson get "$name")
  [ -n "$got" ] || die "There is no server called $name."
  read -r ip role <<< "$got"
  [ "$role" != primary ] || die "$name is the primary. Make another server the primary first."
  vip=$(get ITFACTORY_VIP)
  mine=$(where "$vip" | awk '{print $2}')
  steps "Leaves the moving address" "Stops the replication, drops its slot" "Takes the servers' key off it" "Checks this server"
  step 1 "Leaves the moving address"
  HA_PEERS="" vip "$vip" > /dev/null
  on "$ip" remote-leave || echo "$ip did not answer: it is taken out here only. Stop IT Factory on it when it comes back (sudo docker compose down)."
  step 2 "Stops the replication, drops its slot"
  if [ "$(cat "$REPL/role" 2>/dev/null)" = primary ]; then REPLICA_YES=yes bash scripts/replica.sh off; fi
  step 3 "Takes the servers' key off it"
  on "$ip" remote-unkey || echo "The key could not be taken off $ip: it did not answer."
  ssh-keygen -R "$ip" -f "$KNOWN" > /dev/null 2>&1 || true
  rm -f "$KNOWN.old"
  step 4 "Checks this server"
  hajson drop "$name"
  bash scripts/check.sh > /dev/null 2>&1 && echo "This server is fine." || echo "Look at: sudo bash scripts/check.sh"
  echo "RESULT {\"removed\": \"$name\"}"
}

primary() {  # NAME: a planned switchover; this server stops taking changes, NAME takes over, then follows it
  need_root
  local name=$1 got ip role vip mine here there lag
  is_name "$name" || die "Not a name."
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
  step 2 "Stops IT Factory here"
  docker compose stop app flows ztf > /dev/null 2>&1 || true
  for _ in $(seq 1 60); do
    lag=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT coalesce(max(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)),-1) FROM pg_stat_replication" 2>/dev/null || echo -1)
    [ "$lag" = 0 ] && break
    sleep 1
  done
  if [ "$lag" != 0 ]; then docker compose up -d > /dev/null; die "$name did not catch up (lag $lag bytes): IT Factory started again here. Nothing was changed."; fi
  step 3 "Promotes $name"
  on "$ip" remote-promote
  step 4 "Moves the moving address"
  for _ in $(seq 1 30); do held "$vip" || break; sleep 2; done
  held "$vip" && die "$vip is still here: see sudo bash scripts/ha.sh status, and on $name."
  step 5 "Makes this server its replica"
  rm -f "$REPL/role"
  pw=$(on "$ip" remote-primary-for "$mine")
  REPLICA_A=$ip REPLICA_PW=$pw REPLICA_DBPW=$(get DB_PASSWORD) REPLICA_YES=yes bash scripts/replica.sh standby > /dev/null
  pw=""
  HA_JOIN=1 HA_PRIORITY=100 HA_PEERS="$ip" vip "$vip" > /dev/null
  on "$ip" remote-vip "$vip" 150 "$mine" > /dev/null
  step 6 "Checks with /health"
  on "$ip" remote-check
  hajson role "$name" primary
  hajson role "$(hostname -s | tr '[:upper:]' '[:lower:]')" replica
  python3 - "$HAJSON" "$mine" <<'PY'
import json, sys
path, mine = sys.argv[1:]
d = json.load(open(path))
for x in d.get("servers", []):
    if x["ip"] == mine:
        x["role"] = "replica"
json.dump(d, open(path, "w"), indent=1)
PY
  on "$ip" remote-list < "$HAJSON" > /dev/null || true
  echo "$name is the primary and holds $vip. This server follows it."
  echo "RESULT {\"primary\": \"$name\"}"
}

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
r_checks() {  # VIP: what a new server must have, said line by line
  local vip=$1 bad=0 n mem used=""
  is_v4 "$vip" || die "Not an address."
  say() { echo "CHECK $1 $2"; [ "$1" = ok ] || bad=1; }
  # shellcheck source=/dev/null
  . /etc/os-release
  [[ "${ID:-}" == rocky && "${VERSION_ID%%.*}" == 10 ]] && say ok "$PRETTY_NAME" || say no "Rocky Linux 10 is needed, this is ${PRETTY_NAME:-unknown}"
  n=$(nproc); [ "$n" -ge 4 ] && say ok "$n vCPU" || say no "$n vCPU: 4 are needed"
  mem=$(awk '/MemTotal/ {print int($2 / 1048576 + 0.5)}' /proc/meminfo); [ "$mem" -ge 15 ] && say ok "$mem GB of memory" || say no "$mem GB of memory: 16 are needed"
  if mountpoint -q /data || [ -n "$(free_disk)" ]; then say ok "a disk for /data"; else say no "no empty second disk for /data"; fi
  [[ "$(ip -4 route get "$vip" 2>/dev/null)" != *" via "* ]] && say ok "same subnet as $vip" || say no "$vip is not in the subnet of this server: Keepalived needs it there"
  chronyc tracking > /dev/null 2>&1 && say ok "time in step (chrony)" || say no "chrony does not run: the time of the servers must be in step"
  for p in 443 5432 5514; do if grep -q . <<< "$(ss -Hltn "sport = :$p" 2>/dev/null)"; then used="$used $p"; fi; done
  [ -z "$used" ] && say ok "ports 443, 5432 and 5514 free" || say no "ports in use:$used"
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
  if [ -n "$origin" ]; then git -C /opt/it-factory remote set-url origin "$origin" 2> /dev/null || git -C /opt/it-factory remote add origin "$origin"; fi
  rm -f "$b"
  echo "IT Factory is in /opt/it-factory on $(hostname -s), at ${commit:0:7}."
}

r_secrets() {  # the files sent by the primary, as one tar on standard input, each put in its place, root only
  local t
  t=$(mktemp -d)
  base64 -d | tar -x -C "$t" --no-same-owner
  install -d -m 700 /etc/it-factory "$SSHDIR"
  install -d -m 755 /etc/it-factory/addons
  install -m 400 -o 10001 -g 10001 "$t/master.key" /etc/it-factory/master.key
  install -m 600 "$t/env" /opt/it-factory/.env
  install -m 600 "$t/vip.conf" "$SECRET"
  install -m 644 "$t/update-signers" /etc/it-factory/update-signers
  install -m 600 "$t/servers-key" "$KEY"
  install -m 644 "$t/servers-key.pub" "$KEY.pub"
  install -m 644 "$t/known_hosts" "$KNOWN"
  rm -rf "$t"
  cd /opt/it-factory
  set_env ITFACTORY_COPY_NAME "$(hostname -s)"   # its own name among the copies of IT Factory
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
  cd /opt/it-factory
  REPLICA_A=$a REPLICA_PW=$pw REPLICA_DBPW=$dbpw REPLICA_YES=yes bash scripts/replica.sh standby
}

r_build() {  # the images, so that a failover starts at once; the updater, so that this server can run the next ops
  cd /opt/it-factory
  docker compose build -q > /dev/null
  bash scripts/install-updater.sh > /dev/null || echo "The updater is installed, but no key may sign updates yet."
  echo "The images of IT Factory and of its add-ons are built on $(hostname -s); they start at a failover."
}

r_vip() {  # VIP PRIORITY PEER: join the moving address
  local vip=$1 prio=$2 peer=$3
  is_v4 "$vip" && is_v4 "$peer" && [[ "$prio" =~ ^[0-9]{1,3}$ ]] || die "Not an address or a priority."
  cd /opt/it-factory
  HA_JOIN=1 HA_PRIORITY=$prio HA_PEERS=$peer vip "$vip"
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

r_primary_for() {  # B: after a switchover, this server sends its changes to B (the old primary); gives the replication password
  local b=$1 me pwf
  is_v4 "$b" || die "Not an address."
  cd /opt/it-factory
  me=$(where "$b" | awk '{print $2}')
  pwf=$(mktemp)
  REPLICA_B=$b REPLICA_A=$me REPLICA_PWFILE=$pwf bash scripts/replica.sh primary > /dev/null
  cat "$pwf"
  rm -f "$pwf"
}

r_leave() {
  systemctl disable -q --now keepalived 2> /dev/null || true
  if [ -d /opt/it-factory ]; then (cd /opt/it-factory && docker compose down > /dev/null 2>&1 || true); fi
  echo "$(hostname -s) left IT Factory: its containers are stopped, its files kept."
}

r_unkey() {  # last: the key and the sudo rule go; after this, IT Factory cannot reach this server any more
  local home
  home=$(getent passwd "$HUSER" | cut -d: -f6)
  [ -n "$home" ] && [ -f "$home/.ssh/authorized_keys" ] && sed -i '/ it-factory-servers$/d' "$home/.ssh/authorized_keys"
  rm -f /etc/sudoers.d/it-factory "$KEY" "$KEY.pub" "$REMOTE"
  echo "The servers' key is off $(hostname -s)."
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
  ssh-keygen -y -f "$KEY.new" > /dev/null 2>&1 || { rm -f "$KEY.new"; die "Not an SSH private key."; }
  mv -f "$KEY.new" "$KEY"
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
}

[ "${HA_LIB:-}" = 1 ] && return 0  # sourced by the tests: the functions only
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
  remove) remove "${2:-}";;
  primary) primary "${2:-}";;
  remote-ping) echo "ok $(hostname -s), $(sed -n 's/^PRETTY_NAME="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' /etc/os-release)";;
  remote-harden) r_harden;;
  remote-checks) r_checks "${2:-}";;
  remote-docker) r_docker;;
  remote-code) r_code "${2:-}" "${3:-}";;
  remote-secrets) r_secrets;;
  remote-standby) r_standby "${2:-}";;
  remote-build) r_build;;
  remote-vip) r_vip "${2:-}" "${3:-}" "${4:-}";;
  remote-check) r_check;;
  remote-commit) git -C /opt/it-factory -c safe.directory='*' rev-parse HEAD;;
  remote-promote) r_promote;;
  remote-primary-for) r_primary_for "${2:-}";;
  remote-leave) r_leave;;
  remote-unkey) r_unkey;;
  remote-addkey) r_addkey "${2:-}";;
  remote-dropkey) r_dropkey "${2:-}";;
  remote-key) r_key;;
  remote-list) r_list;;
  logs-of) logs_of "${2:-}" "${3:-}";;
  remote-logs) r_logs "${2:-}";;
  *) sed -n '2,11p' "$0"; exit 1;;
esac
