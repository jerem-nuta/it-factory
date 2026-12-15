#!/usr/bin/env bash
# Bring an Adminbox server (2.0 to 2.1) into a new IT Factory server: its database and its master key.
# Everything already in this IT Factory is replaced. Run it once, on the new server, right after setup.sh.
#
#   1. On the Adminbox server:        cd /opt/adminbox && sudo bash scripts/backup.sh
#      It prints the file it made, such as /opt/adminbox/backups/adminbox-2026-12-15-120000.dump
#   2. Copy that file and /etc/adminbox/master.key to this server, in /root (scp as root, or through your PC).
#   3. Here:                          cd /opt/it-factory && sudo bash scripts/import-adminbox.sh /root/adminbox-2026-12-15-120000.dump /root/master.key
#
# The data stays encrypted with the Adminbox key: that key becomes the key of this server (the key made by
# setup.sh is kept next to it, as master.key.before-import). IT Factory then updates the database to its own
# version when it starts, and shows the name IT Factory where Adminbox was the name.
set -euo pipefail
cd "$(dirname "$0")/.."
DUMP=${1:?Give the .dump made by scripts/backup.sh on the Adminbox server}
OLDKEY=${2:?Give the master.key of the Adminbox server}
KEY=/etc/it-factory/master.key
[ -s "$DUMP" ] || { echo "$DUMP does not exist or is empty." >&2; exit 1; }
[ -s "$OLDKEY" ] || { echo "$OLDKEY does not exist or is empty." >&2; exit 1; }
python3 -c 'import base64, sys; k = base64.b64decode(open(sys.argv[1]).read().strip(), validate=True); sys.exit(len(k) != 32)' "$OLDKEY" 2> /dev/null \
  || { echo "$OLDKEY is not a master key: 32 random bytes written in base64, as in /etc/adminbox/master.key." >&2; exit 1; }
[ -s "$KEY" ] || { echo "Run scripts/setup.sh first: $KEY is missing." >&2; exit 1; }
grep -q "builtin-db" .env 2> /dev/null || { echo "This server uses a PostgreSQL of its own, not the one that comes with IT Factory: restore $DUMP there with pg_restore --no-owner, install $OLDKEY as $KEY (owner 10001, mode 400), then start IT Factory." >&2; exit 1; }
docker compose up -d db > /dev/null
for _ in $(seq 1 30); do docker compose exec -T db pg_isready -q -U itfactory -d itfactory && break; sleep 2; done
docker compose exec -T db pg_restore --list < "$DUMP" > /dev/null 2>&1 || { echo "$DUMP is not a copy made by scripts/backup.sh." >&2; exit 1; }
docker compose exec -T db pg_restore --list < "$DUMP" | grep -q 'TABLE DATA public alembic_version' \
  || { echo "$DUMP has no version table: it was not made by Adminbox 2.0 or later." >&2; exit 1; }

if [ "${3:-}" != "--yes" ]; then
  read -rp "Replace everything in IT Factory with the Adminbox data of $DUMP? Type yes: " ANSWER
  [ "$ANSWER" = yes ] || { echo "Nothing was changed."; exit 1; }
fi

docker compose stop app
if ! cmp -s "$OLDKEY" "$KEY"; then
  cp -a "$KEY" "$KEY.before-import"
  install -m 400 -o 10001 -g 10001 "$OLDKEY" "$KEY"   # IT Factory runs as user 10001 in its container
  echo "Master key:  the Adminbox key is now $KEY (the one made by setup.sh is in $KEY.before-import)"
fi
docker compose exec -T db dropdb -U itfactory --if-exists --force itfactory
docker compose exec -T db createdb -U itfactory itfactory
docker compose exec -T db pg_restore -U itfactory -d itfactory --no-owner --exit-on-error < "$DUMP"
docker compose up -d
echo "Imported. IT Factory updates the database when it starts; then check it: sudo bash scripts/check.sh"
echo "Everyone signs in again. Remove $OLDKEY from /root once the check passes: sudo shred -u $OLDKEY"
