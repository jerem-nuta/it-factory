#!/usr/bin/env bash
# A copy of the database that comes with IT Factory, in ./backups. Keeps the last 14.
# Secrets inside stay encrypted: to use it you also need /etc/it-factory/master.key, and /etc/it-factory/vault/vault.key
# once the vault has its own key (2.4b, Maintenance, Keys). The break-glass file carries both.
# 2.3b, three servers (PostgreSQL under Patroni): the copy is read from the server whose PostgreSQL takes changes.
#   sudo bash scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
KEEP=${KEEP:-14}
install -d -m 700 backups
FILE="backups/it-factory-$(date +%Y-%m-%d-%H%M%S).dump"
umask 077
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
# Sessions are left out: after a restore, everyone signs in again.
SKIP=(--exclude-table-data=session --exclude-table-data=login_attempt --exclude-table-data=sso_state)
if [[ ",$(env_of COMPOSE_PROFILES)," == *,ha3,* ]]; then
  # The address IT Factory uses: every server, libpq takes the one that takes changes.
  URL=$(libpq_url)
  [ -n "$(env_of DATABASE_URL)" ] || { echo "DATABASE_URL is not in .env: this server does not use PostgreSQL under Patroni yet." >&2; exit 1; }
  # shellcheck disable=SC2016  # $PGPASSWORD and $@ are for the shell in the container
  printf '%s\n' "$(env_of DB_PASSWORD)" | docker compose --profile ha3 exec -T pg sh -c 'IFS= read -r PGPASSWORD; export PGPASSWORD; exec pg_dump "$@"' pg_dump \
    -d "$URL" --format=custom "${SKIP[@]}" > "$FILE.part"
  docker compose --profile ha3 exec -T pg pg_restore --list < "$FILE.part" > /dev/null   # an unreadable copy stops here
else
  docker compose exec -T db pg_dump -U itfactory -d itfactory --format=custom "${SKIP[@]}" > "$FILE.part"
  docker compose exec -T db pg_restore --list < "$FILE.part" > /dev/null   # an unreadable copy stops here
fi
mv "$FILE.part" "$FILE"
find backups -maxdepth 1 -name 'it-factory-*.dump' -printf '%T@ %p\n' | sort -rn | awk -v keep="$KEEP" 'NR > keep { print $2 }' | xargs -r rm -f --
echo "Saved: $PWD/$FILE ($(stat -c %s "$FILE") bytes)"
