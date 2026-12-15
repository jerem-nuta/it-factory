#!/bin/bash
# Logs and monitoring (1.2): Prometheus and Grafana next to IT Factory, on Docker. Run as root in /opt/it-factory, once IT Factory runs:
#   bash scripts/setup-monitoring.sh
# It asks for the token made in Administration, Logs and monitoring. Run it again to give a new token: the rest is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Run scripts/setup.sh first."; exit 1; }
set -a; . ./.env; set +a
DIR=${MONITORING_DIR:-/etc/it-factory/monitoring}
# The address chosen in General settings (1.8b); the one of .env when IT Factory does not answer.
HOST=$(docker compose exec -T app python -m itfactory host 2>/dev/null | tail -n1 || true)
HOST=${HOST:-$ITFACTORY_HOST}
PORT=${HTTPS_PORT:-443}
install -d -m 755 "$DIR"

echo "In IT Factory, Administration, Logs and monitoring: tick \"Publish the numbers for Prometheus\", then click \"Make a token\"."
read -rsp "Paste the token here, then press Enter: " TOKEN; echo
[[ "$TOKEN" =~ ^abx_[A-Za-z0-9_-]{30,}$ ]] || { echo "This is not a token of IT Factory: it starts with abx_."; exit 1; }
printf '%s' "$TOKEN" > "$DIR/it-factory.token"
chown 65534:65534 "$DIR/it-factory.token"; chmod 400 "$DIR/it-factory.token"

# Prometheus trusts the last certificate that IT Factory sends: the CA of its chain, or itself when it is self-signed.
openssl s_client -connect "127.0.0.1:$PORT" -servername "$HOST" -showcerts </dev/null 2>/dev/null \
  | awk '/-----BEGIN CERTIFICATE-----/{c=""} {c=c $0 "\n"} /-----END CERTIFICATE-----/{last=c} END{printf "%s", last}' > "$DIR/it-factory-ca.pem"
grep -q "BEGIN CERTIFICATE" "$DIR/it-factory-ca.pem" || { echo "IT Factory did not answer on port $PORT: start it first."; exit 1; }
chmod 644 "$DIR/it-factory-ca.pem"

cat > "$DIR/prometheus.yml" <<EOF
# Made by scripts/setup-monitoring.sh. Prometheus reads IT Factory every 30 seconds, over HTTPS, on the network "monitoring".
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: it-factory
    scheme: https
    metrics_path: /metrics
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/it-factory.token
    tls_config:
      ca_file: /etc/prometheus/it-factory-ca.pem
      server_name: $HOST
    static_configs:
      - targets: ['app:8443']
EOF
chmod 644 "$DIR/prometheus.yml"

# Grafana: HTTPS with a self-signed certificate (put one from your CA in grafana.crt and grafana.key later), and its admin password.
if [ ! -f "$DIR/grafana.key" ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=$HOST" -addext "subjectAltName=DNS:$HOST" \
    -keyout "$DIR/grafana.key" -out "$DIR/grafana.crt" 2>/dev/null
fi
[ -f "$DIR/grafana-admin.txt" ] || (umask 077; openssl rand -base64 30 | tr -d '/+=\n' > "$DIR/grafana-admin.txt")
chown 472:0 "$DIR/grafana.key" "$DIR/grafana.crt" "$DIR/grafana-admin.txt"
chmod 400 "$DIR/grafana.key" "$DIR/grafana-admin.txt"; chmod 444 "$DIR/grafana.crt"

# The profile "monitoring" in .env, next to the others
if grep -q '^COMPOSE_PROFILES=' .env; then
  grep -q '^COMPOSE_PROFILES=.*monitoring' .env || sed -i -E 's/^COMPOSE_PROFILES=(.+)$/COMPOSE_PROFILES=\1,monitoring/; s/^COMPOSE_PROFILES=$/COMPOSE_PROFILES=monitoring/' .env
else
  echo "COMPOSE_PROFILES=monitoring" >> .env
fi
docker compose up -d
docker compose restart prometheus >/dev/null
echo
echo "Grafana: https://$HOST:${GRAFANA_PORT:-3000}  (dashboard IT Factory, in the folder IT Factory)"
echo "User: admin. Password: in $DIR/grafana-admin.txt"
