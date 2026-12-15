#!/usr/bin/env bash
# Flow logs (2.2): turn on the receiver of the hit logs of Flow Network Security (the Compose profile "flows").
#   sudo bash scripts/setup-flows.sh        turn it on: port 5514, TCP and UDP, on the address of this server
#   sudo bash scripts/setup-flows.sh off    stop it (the totals already kept stay in the database)
# Docker publishes the port itself, past firewalld: the receiver itself reads only the Prism Central addresses
# ticked in Administration, Flow logs (or given with: python -m itfactory flows-settings --allow ...), and drops
# and counts the others. Prefer TCP: a UDP line lost on the way is never known.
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

if [ "${1:-}" = off ]; then
  docker compose stop flows 2> /dev/null || true
  docker compose rm -f flows 2> /dev/null || true
  set_env COMPOSE_PROFILES "$(profiles off)"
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
1. Tell it which Prism Centrals to read (their addresses), for example:
     sudo docker compose exec app python -m itfactory flows-settings --allow 10.68.40.53 10.68.253.59
2. In each Prism Central, as an admin: Prism Central Settings, Syslog Server, + Configure Syslog Server:
     server name it-factory-flows, IP address $ADDRESS, port $PORT, transport TCP.
   Then Data Sources, Edit: tick Security Policy Hitlogs, level Informational. Save.
3. In each security policy, turn its policy hit logs on.
EOF
