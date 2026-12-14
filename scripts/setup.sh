#!/usr/bin/env bash
# First installation on this server. It never replaces a key or a password that already exists.
#   sudo bash scripts/setup.sh adminbox.myhomelab.local
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "$(id -u)" != 0 ]; then echo "Run it with sudo." >&2; exit 1; fi
command -v docker >/dev/null || { echo "Install Docker first." >&2; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Install docker-compose-plugin first." >&2; exit 1; }

KEY=/etc/adminbox/master.key
if [ -s "$KEY" ]; then
  echo "Master key:  kept ($KEY)"
else
  install -d -m 700 /etc/adminbox
  (umask 077 && head -c 32 /dev/urandom | base64 > "$KEY")
  echo "Master key:  created ($KEY)"
fi
# Adminbox runs as user 10001 in its container. Only that user and root can read the key.
chown 10001:10001 "$KEY"
chmod 400 "$KEY"

if [ -f .env ]; then
  echo "Settings:    kept ($PWD/.env)"
else
  HOST="${1:-}"
  if [ -z "$HOST" ]; then read -rp "Name people will type in their browser, such as adminbox.myhomelab.local: " HOST; fi
  if ! [[ "$HOST" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]]; then echo "This name is not valid: $HOST" >&2; exit 1; fi
  PASSWORD=$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')
  (umask 077 && sed -e "s/^ADMINBOX_HOST=.*/ADMINBOX_HOST=$HOST/" -e "s/^DB_PASSWORD=.*/DB_PASSWORD=$PASSWORD/" -e "s/^ADMINBOX_COPY_NAME=.*/ADMINBOX_COPY_NAME=$(hostname -s)/" .env.example > .env)
  echo "Settings:    created ($PWD/.env)"
fi
chmod 600 .env
docker compose config --quiet && echo "Ready.       Next: sudo docker compose up -d --build"
