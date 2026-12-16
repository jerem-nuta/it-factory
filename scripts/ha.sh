#!/usr/bin/env bash
# 2.3: the servers of IT Factory. Run as root on an IT Factory server, in its folder.
#   sudo bash scripts/ha.sh vip 10.68.40.70     the moving address of IT Factory on this server (Keepalived), even when it is the only one
#   sudo bash scripts/ha.sh status              who holds the moving address, and what Keepalived says
#   sudo bash scripts/ha.sh vip-off             take the moving address off this server (the name must point to the server again)
# Point the DNS name of IT Factory, and the syslog of each Prism Central, to the moving address, never to a server:
# when a server is added, removed or lost, the address moves and nothing else changes.
set -euo pipefail
cd "$(dirname "$0")/.."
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

vip() {
  local vip=${1:-} w dev src pfx pass port prio
  [ "$(id -u)" = 0 ] || die "Run it with sudo."
  [ -f .env ] || die "Run scripts/setup.sh first."
  is_v4 "$vip" || die "Give the moving address, such as: sudo bash scripts/ha.sh vip 10.68.40.70"
  w=$(where "$vip") || die "This server has no route to $vip."
  read -r dev src pfx <<< "$w"
  [ "$src" != "$vip" ] || die "$vip is the address of this server. The moving address must be a free address of the same subnet."
  if ! held "$vip" && ping -c 1 -W 1 "$vip" >/dev/null 2>&1; then
    die "$vip answers on the network already. Choose a free address of the subnet of $src."
  fi
  command -v keepalived >/dev/null || dnf -y -q install keepalived || die "Keepalived could not be installed: check the lab mirror (dnf repolist)."
  # shellcheck source=/dev/null
  if [ -f "$SECRET" ]; then . "$SECRET"; fi
  pass=${VIP_PASS:-$(head -c 6 /dev/urandom | od -An -tx1 | tr -d ' \n')}
  port=$(get HTTP_PORT); port=${port:-80}
  prio=${VIP_PRIORITY:-150}
  (umask 077; printf 'VIP=%s\nVIP_PASS=%s\nVIP_PRIORITY=%s\nVIP_PEERS="%s"\nVIP_VRID=%s\n' "$vip" "$pass" "$prio" "${VIP_PEERS:-}" "${VIP_VRID:-}" > "$SECRET")
  check_script
  # shellcheck disable=SC2086
  (umask 077; conf "$vip" "$pfx" "$dev" "$src" "$prio" "$pass" "$port" ${VIP_PEERS:-} > "$CONF")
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
  systemctl restart keepalived
  if [ -n "$(docker compose ps -q app 2>/dev/null)" ]; then docker compose up -d >/dev/null 2>&1 || true; fi  # the add-ons follow the new address
  for _ in $(seq 1 20); do held "$vip" && break; sleep 2; done
  if held "$vip"; then
    echo "The moving address $vip is on this server ($src, $dev)."
  else
    echo "Keepalived runs, but $vip is not on this server yet: IT Factory must answer on http://127.0.0.1:$port/health. See: sudo bash scripts/ha.sh status"
  fi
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

case "${1:-}" in
  vip) vip "${2:-}";;
  conf) shift; conf "$@";;
  status) status;;
  vip-off) vip_off;;
  *) sed -n '2,8p' "$0"; exit 1;;
esac
