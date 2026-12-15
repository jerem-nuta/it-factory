#!/usr/bin/env bash
# Put back a copy made by scripts/backup.sh. Everything in IT Factory now is replaced.
#   sudo bash scripts/restore.sh backups/it-factory-2026-12-10-020000.dump
set -euo pipefail
cd "$(dirname "$0")/.."
FILE=${1:?Give the file to restore}
[ -s "$FILE" ] || { echo "$FILE does not exist or is empty." >&2; exit 1; }
docker compose exec -T db pg_restore --list < "$FILE" > /dev/null || { echo "$FILE is not a copy made by scripts/backup.sh." >&2; exit 1; }
if [ "${2:-}" != "--yes" ]; then
  read -rp "Replace everything in IT Factory with $FILE? Type yes: " ANSWER
  [ "$ANSWER" = yes ] || { echo "Nothing was changed."; exit 1; }
fi
docker compose stop app
docker compose exec -T db dropdb -U itfactory --if-exists --force itfactory
docker compose exec -T db createdb -U itfactory itfactory
docker compose exec -T db pg_restore -U itfactory -d itfactory --no-owner --exit-on-error < "$FILE"
docker compose up -d
echo "Restored. Everyone signs in again."
