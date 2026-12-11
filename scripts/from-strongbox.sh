#!/usr/bin/env bash
# Bring everything from Strongbox 1.0c (or older) into Adminbox, once, after the switch to Adminbox.
# Everything in Adminbox now is replaced by the Strongbox data. Everyone signs in again.
#   sudo bash scripts/from-strongbox.sh
# It reads the old database straight from its Docker volume (strongbox_db18). To use a backup instead:
#   sudo bash scripts/from-strongbox.sh backups/strongbox-2026-12-11-150051.dump
# The old master key is read from /etc/strongbox/master.key (OLD_KEY=... to give another file).
# Nothing of Strongbox is changed or deleted.
set -euo pipefail
cd "$(dirname "$0")/.."
OLD_KEY=${OLD_KEY:-/etc/strongbox/master.key}
FILE=${1:-}
[ -f .env ] || { echo "No .env here: run this in the Adminbox folder, after the switch to Adminbox." >&2; exit 1; }
[ -s "$OLD_KEY" ] || { echo "The master key of Strongbox is not in $OLD_KEY. Give it with OLD_KEY=/path/to/master.key" >&2; exit 1; }
IMAGE=$(sed -n 's/^POSTGRES_IMAGE=//p' .env | tail -1)
IMAGE=${IMAGE:-postgres:18}
docker compose ps --status running db | grep -q db || { echo "The database of Adminbox is not running. Start it: sudo docker compose up -d" >&2; exit 1; }

if [ -z "$FILE" ]; then
  docker volume inspect strongbox_db18 > /dev/null 2>&1 || { echo "There is no volume strongbox_db18. Give a backup file instead: sudo bash scripts/from-strongbox.sh backups/strongbox-....dump" >&2; exit 1; }
  install -d -m 700 backups
  FILE="backups/from-strongbox-$(date +%Y-%m-%d-%H%M%S).dump"
  echo "Reading the Strongbox database from the volume strongbox_db18 ..."
  # A temporary PostgreSQL on the old volume, with no network at all. It is removed afterwards.
  docker rm -f adminbox-from-strongbox > /dev/null 2>&1 || true
  # Its password is in the old settings, set aside as .env.strongbox during the switch.
  OLD_PASSWORD=$(sed -n 's/^DB_PASSWORD=//p' .env.strongbox 2> /dev/null | tail -1)
  docker run -d --name adminbox-from-strongbox --network none -e PGPASSWORD="$OLD_PASSWORD" \
    -v strongbox_db18:/var/lib/postgresql "$IMAGE" > /dev/null
  trap 'docker rm -f adminbox-from-strongbox > /dev/null 2>&1 || true' EXIT
  for _ in $(seq 1 60); do
    docker exec adminbox-from-strongbox pg_isready -q -U strongbox -d strongbox 2> /dev/null && break
    sleep 1
  done
  docker exec adminbox-from-strongbox pg_isready -q -U strongbox -d strongbox || { echo "The old database did not start:" >&2; docker logs --tail 20 adminbox-from-strongbox >&2; exit 1; }
  umask 077
  docker exec adminbox-from-strongbox pg_dump -U strongbox -d strongbox --format=custom \
    --exclude-table-data=session --exclude-table-data=login_attempt --exclude-table-data=sso_state > "$FILE.part"
  mv "$FILE.part" "$FILE"
  docker rm -f adminbox-from-strongbox > /dev/null
  echo "Saved a copy: $PWD/$FILE"
fi
[ -s "$FILE" ] || { echo "$FILE does not exist or is empty." >&2; exit 1; }
docker compose exec -T db pg_restore --list < "$FILE" > /dev/null || { echo "$FILE is not a database copy." >&2; exit 1; }

if [ "${2:-}" != "--yes" ]; then
  read -rp "Replace everything in Adminbox with the Strongbox data? Type yes: " ANSWER
  [ "$ANSWER" = yes ] || { echo "Nothing was changed."; exit 1; }
fi
docker compose stop app
docker compose exec -T db dropdb -U adminbox --if-exists --force adminbox
docker compose exec -T db createdb -U adminbox adminbox
docker compose exec -T db pg_restore -U adminbox -d adminbox --no-owner --exit-on-error < "$FILE"
# The data is still encrypted with the key of Strongbox: encrypt it again with the key of Adminbox.
docker compose run --rm --no-deps -v "$(realpath "$OLD_KEY")":/run/secrets/strongbox.key:ro,z app from-strongbox /run/secrets/strongbox.key
# The extra CA certificates (Administration > Certificates), if any.
if docker volume inspect strongbox_data > /dev/null 2>&1; then
  docker run --rm --network none -v strongbox_data:/old:ro -v adminbox_data:/new "$IMAGE" \
    sh -c '[ ! -f /old/ca-bundle.pem ] || cp -p /old/ca-bundle.pem /new/ca-bundle.pem'
fi
docker compose up -d
echo "Done. Sign in to Adminbox: your Strongbox data is there."
echo "The emergency account is the one of Strongbox again. To make a new password:"
echo "  sudo docker compose exec app python -m adminbox set-emergency-password"
