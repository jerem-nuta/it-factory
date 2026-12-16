#!/usr/bin/env bash
# First installation on this server. It never replaces a key or a password that already exists.
#   sudo bash scripts/setup.sh it-factory.myhomelab.local 10.68.40.70
# 2.3: the second word is the moving address of IT Factory (a free address of this server's subnet), held by Keepalived:
# the DNS name points to it, never to a server, so that servers can be added or lost later without changing the name.
# Without it, IT Factory answers on this server's own address; scripts/ha.sh vip adds it later.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "$(id -u)" != 0 ]; then echo "Run it with sudo." >&2; exit 1; fi
command -v docker >/dev/null || { echo "Install Docker first." >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Install docker-compose-plugin first." >&2; exit 1; }

KEY=/etc/it-factory/master.key
if [ -s "$KEY" ]; then
  echo "Master key:  kept ($KEY)"
else
  install -d -m 700 /etc/it-factory
  (umask 077 && head -c 32 /dev/urandom | base64 > "$KEY")
  echo "Master key:  created ($KEY)"
fi
# IT Factory runs as user 10001 in its container. Only that user and root can read the key.
chown 10001:10001 "$KEY"
chmod 400 "$KEY"

if [ -f .env ]; then
  echo "Settings:    kept ($PWD/.env)"
else
  HOST="${1:-}"
  if [ -z "$HOST" ]; then read -rp "Name people will type in their browser, such as it-factory.myhomelab.local: " HOST; fi
  if ! [[ "$HOST" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]]; then echo "This name is not valid: $HOST" >&2; exit 1; fi
  PASSWORD=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')
  (umask 077 && sed -e "s/^ITFACTORY_HOST=.*/ITFACTORY_HOST=$HOST/" -e "s/^DB_PASSWORD=.*/DB_PASSWORD=$PASSWORD/" -e "s/^ITFACTORY_COPY_NAME=.*/ITFACTORY_COPY_NAME=$(hostname -s)/" .env.example > .env)
  echo "Settings:    created ($PWD/.env)"
fi
chmod 600 .env
# 2.2: where the add-ons keep their tokens (scripts/setup-ztf.sh). IT Factory reads it, read only.
install -d -m 755 /etc/it-factory/addons
VIP="${2:-}"
if [ -z "$VIP" ] && [ -z "$(grep -E '^ITFACTORY_VIP=' .env | cut -d= -f2-)" ] && [ -t 0 ]; then
  read -rp "Moving address of IT Factory, a free address of this subnet, such as 10.68.40.70 (Enter: none for now): " VIP
fi
docker compose config --quiet
if [ -n "$VIP" ]; then bash scripts/ha.sh vip "$VIP"; fi
echo "Ready.       Next: sudo docker compose up -d --build"
