#!/usr/bin/env bash
# Put back a copy made by scripts/backup.sh. Everything in Adminbox now is replaced.
#   sudo bash scripts/restore.sh backups/adminbox-2026-12-10-020000.dump
set -euo pipefail
cd "$(dirname "$0")/.."
FILE=${1:?Give the file to restore}
[ -s "$FILE" ] || { echo "$FILE does not exist or is empty." >&2; exit 1; }
docker compose exec -T db pg_restore --list < "$FILE" > /dev/null || { echo "$FILE is not a copy made by scripts/backup.sh." >&2; exit 1; }
if [ "${2:-}" != "--yes" ]; then
  read -rp "Replace everything in Adminbox with $FILE? Type yes: " ANSWER
  [ "$ANSWER" = yes ] || { echo "Nothing was changed."; exit 1; }
fi
docker compose stop app
docker compose exec -T db dropdb -U adminbox --if-exists --force adminbox
docker compose exec -T db createdb -U adminbox adminbox
docker compose exec -T db pg_restore -U adminbox -d adminbox --no-owner --exit-on-error < "$FILE"
docker compose up -d
echo "Restored. Everyone signs in again."
