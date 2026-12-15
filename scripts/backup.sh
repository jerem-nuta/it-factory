#!/usr/bin/env bash
# A copy of the database that comes with IT Factory, in ./backups. Keeps the last 14.
# Secrets inside stay encrypted: to use it you also need /etc/it-factory/master.key.
#   sudo bash scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
KEEP=${KEEP:-14}
install -d -m 700 backups
FILE="backups/it-factory-$(date +%Y-%m-%d-%H%M%S).dump"
umask 077
# Sessions are left out: after a restore, everyone signs in again.
docker compose exec -T db pg_dump -U itfactory -d itfactory --format=custom \
  --exclude-table-data=session --exclude-table-data=login_attempt --exclude-table-data=sso_state > "$FILE.part"
docker compose exec -T db pg_restore --list < "$FILE.part" > /dev/null   # an unreadable copy stops here
mv "$FILE.part" "$FILE"
find backups -maxdepth 1 -name 'it-factory-*.dump' -printf '%T@ %p\n' | sort -rn | awk -v keep="$KEEP" 'NR > keep { print $2 }' | xargs -r rm -f --
echo "Saved: $PWD/$FILE ($(stat -c %s "$FILE") bytes)"
