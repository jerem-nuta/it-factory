#!/usr/bin/env bash
# Flow logs (2.2): turn on the receiver of the hit logs of Flow Network Security (the Compose profile "flows").
#   sudo bash scripts/setup-flows.sh        turn it on: port 5514, TCP and UDP, on the address of this server
#   sudo bash scripts/setup-flows.sh off    stop it (the totals already kept stay in the database)
#   sudo bash scripts/setup-flows.sh firewall    2.3: write the allowed senders in this server's firewall, or take them out
#                                             (Maintenance, Add-ons asks it of every server when the list changes)
# Administration, Add-ons runs this same script, through the updater. Docker publishes the port itself, past
# firewalld: the receiver itself reads only the Prism Central addresses ticked in Administration, Add-ons, Flow logs,
# and drops and counts the others. Prefer TCP: a UDP line lost on the way is never known.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Run scripts/setup.sh first." >&2; exit 1; }

set_env() {  # KEY VALUE: set or add a line of .env
  if grep -qE "^$1=" .env; then sed -i "s#^$1=.*#$1=$2#" .env; else echo "$1=$2" >> .env; fi
}
profiles() {
  local now; now=$(grep -E '^COMPOSE_PROFILES=' .env | cut -d= -f2- || true)
  python3 - "$1" "$now" <<'EOF'
import sys
want, now = sys.argv[1], [p for p in sys.argv[2].split(",") if p and p != "flows"]
print(",".join(now + (["flows"] if want == "on" else [])))
EOF
}

# 2.3: Docker publishes past firewalld, so the allowed senders go in DOCKER-USER, the chain Docker looks at first.
# The list is kept in /etc/it-factory/flows-allow, so that a service puts the rules back at each start, without the app.
ALLOWED=/etc/it-factory/flows-allow
apply_firewall() {
  local port ip proto
  port=$(grep -E '^FLOWS_PORT=' .env | cut -d= -f2 || true); port=${port:-5514}
  for proto in tcp udp; do
    while iptables -D DOCKER-USER -p "$proto" -m conntrack --ctorigdstport "$port" -j IT-FACTORY-FLOWS 2>/dev/null; do :; done
  done
  iptables -F IT-FACTORY-FLOWS 2>/dev/null && iptables -X IT-FACTORY-FLOWS 2>/dev/null || true
  if [ "$(head -1 "$ALLOWED" 2>/dev/null)" != "fw on" ]; then
    echo "Firewall: Flow logs are not limited in the firewall of this server (the receiver still reads only the allowed senders)."
    return 0
  fi
  iptables -N DOCKER-USER 2>/dev/null || true
  iptables -N IT-FACTORY-FLOWS
  while read -r ip; do
    [[ "$ip" =~ ^[0-9.]+$ ]] && iptables -A IT-FACTORY-FLOWS -s "$ip" -j RETURN
  done < <(tail -n +2 "$ALLOWED")
  iptables -A IT-FACTORY-FLOWS -j DROP
  for proto in tcp udp; do iptables -I DOCKER-USER -p "$proto" -m conntrack --ctorigdstport "$port" -j IT-FACTORY-FLOWS; done
  echo "Firewall: port $port takes lines only from $(tail -n +2 "$ALLOWED" | paste -sd ' ' -) on this server."
}
if [ "${1:-}" = firewall ]; then
  OUT=$(docker compose exec -T app python -m itfactory flows-settings --addresses) || { echo "IT Factory does not answer: start it first." >&2; exit 1; }
  (umask 022; printf '%s\n' "$OUT" > "$ALLOWED")
  cat > /etc/systemd/system/it-factory-flows-firewall.service <<UNIT
[Unit]
Description=IT Factory: the allowed senders of Flow logs in the firewall (DOCKER-USER)
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
WorkingDirectory=$PWD
ExecStart=/usr/bin/bash $PWD/scripts/setup-flows.sh firewall-again

[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable -q it-factory-flows-firewall.service
  apply_firewall
  exit 0
fi
if [ "${1:-}" = firewall-again ]; then apply_firewall; exit 0; fi

if [ "${1:-}" = off ]; then
  docker compose stop flows 2> /dev/null || true
  docker compose rm -f flows 2> /dev/null || true
  set_env COMPOSE_PROFILES "$(profiles off)"
  if [ -f "$ALLOWED" ]; then  # 2.3: the firewall rules go too
    echo "fw off" > "$ALLOWED"
    apply_firewall > /dev/null
    systemctl disable -q it-factory-flows-firewall.service 2> /dev/null || true
  fi
  echo "Flow logs are off. Take it-factory-flows out of the syslog servers of each Prism Central too."
  exit 0
fi

ADDRESS=$(ip -4 route get 1.1.1.1 2> /dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p')
[ -n "$ADDRESS" ] || { echo "No IPv4 address with a default route on this server." >&2; exit 1; }
grep -qE '^FLOWS_PORT=' .env || set_env FLOWS_PORT 5514
set_env FLOWS_ADDRESS "$ADDRESS"
set_env COMPOSE_PROFILES "$(profiles on)"
docker compose up -d
for _ in $(seq 1 20); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' it-factory-flows-1 2> /dev/null)" = healthy ] && break
  sleep 3
done
PORT=$(grep -E '^FLOWS_PORT=' .env | cut -d= -f2)
docker compose exec -T app python -m itfactory flows-settings
cat <<EOF

The receiver listens on $ADDRESS port $PORT (TCP and UDP).
1. In IT Factory, Administration, Add-ons, Flow logs: tick the Prism Centrals it reads, then Save.
2. In each Prism Central, as an admin: Prism Central Settings, Syslog Server, + Configure Syslog Server:
     server name it-factory-flows, IP address $ADDRESS, port $PORT, transport TCP.
   Then Data Sources, Edit: tick Security Policy Hitlogs, level Informational. Save.
3. In each security policy, turn its policy hit logs on.
EOF
