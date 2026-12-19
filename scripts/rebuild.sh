#!/usr/bin/env bash
# 2.3b, scenario 1: IT Factory again on a new VM, from the last export in Nutanix Objects, when its only server is lost.
# The new VM: Rocky Linux 10 like the lost one (4 vCPU, 16 GB, a second disk for /data), with its address if you can,
# and the code in /opt/it-factory (git clone). Docker is installed on the second disk if it is not there yet. Then:
#   cd /opt/it-factory && sudo bash scripts/rebuild.sh
# It asks for the name and the moving address of IT Factory, the master key, the vault key (2.4b, when the vault had its
# own; Enter when not), the bucket and its keys, then the export password. Only the master key is written down, in its own
# file, root and IT Factory only; the secret key of the bucket and the export password go to IT Factory on standard input,
# never on a command line.
# Unattended answers (the tests): REBUILD_NAME, REBUILD_VIP, REBUILD_S3_ENDPOINT, REBUILD_S3_BUCKET, REBUILD_S3_PREFIX,
# REBUILD_S3_ACCESS, REBUILD_S3_CA (a file), REBUILD_EXPORT, REBUILD_DOCKER, REBUILD_REPLACE; the secrets are always asked.
# 2.5f: with Restore to any minute on, "minute" in place of "export" brings back the last second (scripts/pitr.sh recover; REBUILD_FROM).
set -euo pipefail
cd "$(dirname "$0")/.."
ETC=${ITFACTORY_ETC:-/etc/it-factory}
KEY=$ETC/master.key
EXPORT=/tmp/it-factory-export     # in the app container, removed at the end
die() { echo "$*" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }
ask() {  # VARIABLE QUESTION [DEFAULT]: the variable already set (unattended), or the answer typed
  local v=${!1:-}
  if [ -z "$v" ]; then read -rp "$2${3:+ [$3]}: " v; v=${v:-${3:-}}; fi
  printf '%s' "$v"
}
ready() {  # wait until IT Factory answers
  for _ in $(seq 1 100); do [ "$(docker compose ps --format '{{.Health}}' app 2> /dev/null)" = healthy ] && return 0; sleep 3; done
  die "IT Factory does not start: sudo docker compose logs --tail 50 app"
}
secret() { local v; read -rsp "$1: " v || [ -n "$v" ]; echo >&2; printf '%s' "$v"; }   # never shown, never kept

[ "$(id -u)" = 0 ] || [ -n "${REBUILD_ANY_USER:-}" ] || die "Run it with sudo."
if [ ! -f docker-compose.yml ] || [ ! -f .env.example ]; then die "Run it in the folder of IT Factory's code (/opt/it-factory)."; fi
if ! command -v docker > /dev/null || ! docker compose version > /dev/null 2>&1; then
  say "0. Docker, on the second disk (/data), as DEPLOYMENT.md step 1 does"
  ANSWER=$(ask REBUILD_DOCKER "Docker is not here. Install it now, on the empty second disk of this VM (formatted for /data)? Type yes")
  [ "$ANSWER" = yes ] || die "Nothing was done. Install Docker first: DEPLOYMENT.md, step 1."
  bash scripts/ha.sh remote-docker
fi

say "1. The name and the moving address of IT Factory, as they were"
NAME=$(ask REBUILD_NAME "The name people type in their browser, such as it-factory.emeagso2026.local")
[[ "$NAME" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] || die "This name is not valid: $NAME"
VIP=$(ask REBUILD_VIP "The moving address, such as 10.68.40.70 (Enter: none, this server's own address)")
[ -z "$VIP" ] || [[ "$VIP" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || die "This is not an IPv4 address: $VIP"

say "2. The master key of the lost server"
if [ -s "$KEY" ]; then
  echo "Kept: $KEY is here already."
else
  MK=$(secret "Paste the master key (one line, from where you keep it), then Enter")
  [[ "$MK" =~ ^[A-Za-z0-9+/=_-]{40,200}$ ]] || die "This is not a master key: one line of letters, digits and + / =. Nothing was written."
  install -d -m 700 "$ETC"
  (umask 077 && printf '%s\n' "$MK" > "$KEY")
  MK=""
  echo "Written: $KEY (only IT Factory and root read it)."
fi

# 2.4b: the vault key too, when the vault had a key of its own (Maintenance, Keys); the break-glass file has it
VKEY=$ETC/vault/vault.key
if [ -s "$VKEY" ]; then
  echo "Kept: $VKEY is here already."
else
  VK=$(secret "Paste the vault key if the vault had its own key (Maintenance, Keys), or press Enter")
  if [ -n "$VK" ]; then
    [[ "$VK" =~ ^[A-Za-z0-9+/]{43}=$ ]] || die "This is not a vault key: one line of 44 letters, digits and + / =. The master key is written, nothing else."
    install -d -m 700 "$ETC/vault"
    (umask 077 && printf '%s\n' "$VK" > "$VKEY")
    chown -R 10001:10001 "$ETC/vault" 2> /dev/null || true
    chmod 400 "$VKEY"
    VK=""
    echo "Written: $VKEY (only IT Factory and root read it)."
  else
    echo "No vault key: the vault had no key of its own."
  fi
fi

say "3. IT Factory, empty, with this key"
bash scripts/setup.sh "$NAME" ${VIP:+"$VIP"}
docker compose up -d --build
ready

for _ in 1 2 3; do
  FROM=$(ask REBUILD_FROM "From the last export, or from Restore to any minute (the last second, when it was on)? Type export or minute" "export")
  [[ "$FROM" =~ ^(export|minute)$ ]] && break
  echo "It is one of the two words: export or minute." >&2
done
[[ "$FROM" =~ ^(export|minute)$ ]] || die "Type export or minute. Run rebuild.sh again: it keeps what is done."
if [ "$FROM" = minute ]; then
  say "4. The last second kept by Restore to any minute"
  bash scripts/pitr.sh recover
  say "5. Checks"
  ready
  bash scripts/check.sh || true
  cat << TEXT

IT Factory runs again here, as it was at that second.
- The name $NAME must point to ${VIP:-the address of this server} (A and PTR records); if the moving address is the one of before, nothing changes.
- Turn the add-ons you had back on: Maintenance, Add-ons (Flow logs, ZTF). Tune it as before: sudo bash scripts/tune-rocky.sh apply
- Updates from the browser, then Restore to any minute again: sudo bash scripts/install-updater.sh, then Maintenance, Restore to any minute.
TEXT
  exit 0
fi

say "4. The bucket in Nutanix Objects where the exports are"
S3_ENDPOINT=$(ask REBUILD_S3_ENDPOINT "Its address, such as https://objects.emeagso2026.local")
[[ "$S3_ENDPOINT" =~ ^https://[A-Za-z0-9.-]+(:[0-9]{1,5})?/?$ ]] || die "Give the address as https://name (HTTPS only)."
S3_BUCKET=$(ask REBUILD_S3_BUCKET "The bucket" "it-factory-exports")
S3_PREFIX=$(ask REBUILD_S3_PREFIX "The folder in it (Enter: none)")
S3_ACCESS=$(ask REBUILD_S3_ACCESS "The access key")
CA=$(ask REBUILD_S3_CA "The CA certificate of Objects, a PEM file on this server (Enter: Objects has a public certificate)")
[ -z "$CA" ] || [ -s "$CA" ] || die "$CA does not exist or is empty."
S3_SECRET=$(secret "The secret key of that access key")
s3() {  # COMMAND ARGS: python -m itfactory COMMAND in the app container; the secret key and the CA go in on standard input
  # shellcheck disable=SC2016  # for the shell in the container
  { printf '%s\n' "$S3_SECRET"; [ -z "$CA" ] || cat "$CA"; } |
    docker compose exec -T -e S3_ENDPOINT="$S3_ENDPOINT" -e S3_BUCKET="$S3_BUCKET" -e S3_PREFIX="$S3_PREFIX" -e S3_ACCESS_KEY="$S3_ACCESS" app sh -c \
      'IFS= read -r S3_SECRET_KEY; export S3_SECRET_KEY; cat > /tmp/s3-ca.pem; if [ -s /tmp/s3-ca.pem ]; then export S3_CA_FILE=/tmp/s3-ca.pem; fi
       exec python -m itfactory "$@"' sh "$@"
}
LIST=$(s3 s3-list) || die "The bucket did not answer: check its address, its keys and its CA, then run rebuild.sh again (it keeps what is done)."
[ -n "$LIST" ] || die "There is no export in $S3_BUCKET/$S3_PREFIX."
echo "The last exports (oldest first):"
tail -5 <<< "$LIST"
NEWEST=$(tail -1 <<< "$LIST" | awk '{print $NF}')
PICK=$(ask REBUILD_EXPORT "The export to restore" "$NEWEST")
grep -qF "  $PICK" <<< "$LIST" || die "$PICK is not in the list."
s3 s3-get "$PICK" "$EXPORT"

say "5. The export, restored"
if [ "$(docker compose exec -T app python -c 'from itfactory import db, dbmove
with db.connect().connect() as c: print("new" if dbmove.untouched(c) else "content")' 2> /dev/null)" = content ]; then
  ANSWER=$(ask REBUILD_REPLACE "This IT Factory has content already. Type replace to replace all of it with $PICK")
  [ "$ANSWER" = replace ] || { docker compose exec -T app rm -f "$EXPORT" /tmp/s3-ca.pem; die "Nothing was replaced."; }
fi
DONE=""
for _ in 1 2 3; do  # a wrong password is asked again; anything else is said once
  # shellcheck disable=SC2016  # for the shell in the container
  if SAID=$(secret "The export password (the one of Maintenance, Replication)" | docker compose exec -T app sh -c \
      'IFS= read -r BACKUP_PASSWORD; export BACKUP_PASSWORD; exec python -m itfactory restore "$@"' sh "$EXPORT" --replace 2>&1); then DONE=yes; fi
  echo "$SAID"
  if [ -n "$DONE" ] || [[ "$SAID" != *"Wrong backup password"* ]]; then break; fi
done
docker compose exec -T app rm -f "$EXPORT" /tmp/s3-ca.pem
[ -n "$DONE" ] || die "The export was not restored. Run rebuild.sh again: what is done is kept."
S3_SECRET=""
docker compose restart app > /dev/null
ready

say "6. Checks"
bash scripts/check.sh || true
WHERE=${VIP:-the address of this server}
cat << TEXT

IT Factory runs again here with $PICK.
- The name $NAME must point to $WHERE (A and PTR records); if the moving address is the one of before, nothing changes.
- Turn the add-ons you had back on: Maintenance, Add-ons (Flow logs, ZTF). Tune it as before: sudo bash scripts/tune-rocky.sh apply
- Updates from the browser: sudo bash scripts/install-updater.sh
- The exports go on as before (their settings came back with the export); look at Maintenance, Replication.
TEXT
