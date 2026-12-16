#!/usr/bin/env bash
# Put back a copy made by scripts/backup.sh. Everything in IT Factory now is replaced.
# 2.3b, three servers: IT Factory stops on every server, the copy goes into the PostgreSQL that takes changes in one
# transaction (all or nothing), then IT Factory starts again everywhere.
#   sudo bash scripts/restore.sh backups/it-factory-2026-12-10-020000.dump
set -euo pipefail
cd "$(dirname "$0")/.."
FILE=${1:?Give the file to restore}
env_of() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
# The address of the database in .env is SQLAlchemy's (?host=ip:port&host=ip:port&...); pg_dump and psql take libpq's
# (ip:port,ip:port), without the password (it goes on standard input), with the CA where the pg container sees it.
libpq_url() {
  local q
  q=$(env_of DATABASE_URL)
  q=${q#*\?}
  printf 'postgresql://itfactory@%s/itfactory?%s' "$(tr '&' '\n' <<< "$q" | sed -n 's/^host=//p' | paste -sd, -)" \
    "$(tr '&' '\n' <<< "$q" | grep -v '^host=' | sed 's#/run/secrets/ha/#/etc/it-factory-ha/#' | paste -sd'&' -)"
}
[ -s "$FILE" ] || { echo "$FILE does not exist or is empty." >&2; exit 1; }
HA3=""
[[ ",$(env_of COMPOSE_PROFILES)," == *,ha3,* ]] && HA3=1
if [ -n "$HA3" ]; then DB=(docker compose --profile ha3 exec -T pg); else DB=(docker compose exec -T db); fi
"${DB[@]}" pg_restore --list < "$FILE" > /dev/null || { echo "$FILE is not a copy made by scripts/backup.sh." >&2; exit 1; }
if [ "${2:-}" != "--yes" ]; then
  read -rp "Replace everything in IT Factory with $FILE? Type yes: " ANSWER
  [ "$ANSWER" = yes ] || { echo "Nothing was changed."; exit 1; }
fi
if [ -z "$HA3" ]; then
  docker compose stop app
  docker compose exec -T db dropdb -U itfactory --if-exists --force itfactory
  docker compose exec -T db createdb -U itfactory itfactory
  docker compose exec -T db pg_restore -U itfactory -d itfactory --no-owner --exit-on-error < "$FILE"
  docker compose up -d
  echo "Restored. Everyone signs in again."
  exit 0
fi
URL=$(libpq_url)
[ -n "$(env_of DATABASE_URL)" ] || { echo "DATABASE_URL is not in .env: this server does not use PostgreSQL under Patroni yet." >&2; exit 1; }
bash scripts/ha.sh apps stop
docker compose stop app flows ztf > /dev/null 2>&1 || true
# The password on the first line, then the copy. The schema is emptied and filled again in one transaction, which is
# committed only when pg_restore read the whole copy: a cut copy, or a line PostgreSQL refuses, changes nothing.
# shellcheck disable=SC2016  # for the shell in the container
IN_PG='IFS= read -r PGPASSWORD; export PGPASSWORD; st=$(mktemp)
{ echo "BEGIN; DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
  if pg_restore --no-owner -f -; then echo "COMMIT;"; else echo "ROLLBACK;"; echo cut > "$st"; fi
} | psql -X -q -v ON_ERROR_STOP=1 -d "$1" > /dev/null
rc=$?; bad=$(cat "$st"); rm -f "$st"; [ "$rc" = 0 ] && [ -z "$bad" ]'
set +e
{ printf '%s\n' "$(env_of DB_PASSWORD)"; cat "$FILE"; } | docker compose --profile ha3 exec -T pg sh -c "$IN_PG" sh "$URL"
RC=("${PIPESTATUS[@]}")   # what counts is the container's side: cat may stop early when pg_restore has read what it needs
set -e
if [ "${RC[1]}" != 0 ]; then
  docker compose up -d > /dev/null
  bash scripts/ha.sh apps start || true
  echo "The copy could not be put back: nothing was changed in the database. IT Factory starts again as it was." >&2
  exit 1
fi
docker compose up -d
bash scripts/ha.sh apps start
echo "Restored on the three servers. Everyone signs in again."
