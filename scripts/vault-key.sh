#!/usr/bin/env bash
# 2.4b: the vault key of IT Factory (DEPLOYMENT, step 44). Run as root on a full IT Factory server, in its folder.
#   sudo bash scripts/vault-key.sh          make the vault key beside the master key, if this server has none
#   sudo bash scripts/vault-key.sh --send   then give the same key to the other full servers (never to a read-only one)
#   sudo bash scripts/vault-key.sh --show   its key id, to compare between servers
# The key is /etc/it-factory/vault/vault.key: 32 random bytes in base64, root and IT Factory (user 10001) only, like
# master.key. IT Factory reads it when it starts again; nothing is sealed with it before Maintenance, Keys, Give the vault
# its own key. Keep a copy where the master key is kept: the break-glass file carries both once the vault has its own key.
set -euo pipefail
cd "$(dirname "$0")/.."
DIR=/etc/it-factory/vault
KEY=$DIR/vault.key
die() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "Run it with sudo."
[ -f .env ] || die "Run scripts/setup.sh first."
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
[ "$(get ITFACTORY_READONLY)" != 1 ] || die "This is a read-only server: it never keeps a key on its disk. Run this on a full server."
key_id() { python3 -c 'import base64, hashlib, sys; k = base64.b64decode(open(sys.argv[1]).read().strip()); print(hashlib.sha256(b"it-factory vault key id" + k).hexdigest()[:8])' "$1"; }  # as Maintenance, Keys shows it

case "${1:-}" in
  ""|--send)
    if [ -s "$KEY" ]; then
      echo "Vault key:   kept ($KEY, key id $(key_id "$KEY"))"
    else
      install -d -m 700 "$DIR"
      (umask 077 && head -c 32 /dev/urandom | base64 > "$KEY")
      echo "Vault key:   created ($KEY, key id $(key_id "$KEY"))"
    fi
    chown 10001:10001 "$DIR" "$KEY"
    chmod 700 "$DIR"
    chmod 400 "$KEY"
    if [ "${1:-}" = --send ]; then
      HAJSON=/etc/it-factory/ha.json
      [ -s "$HAJSON" ] || die "No other servers here (Deployment and recovery). The key is on this one only."
      [ -s /root/.ssh/it-factory-servers ] || die "No servers' key on this server: run it on the server that holds the moving address."
      mine=$(hostname -I | tr ' ' '\n')
      for ip in $(python3 -c 'import json, sys; print(" ".join(x["ip"] for x in json.load(open(sys.argv[1])).get("servers", []) if x.get("ip")))' "$HAJSON"); do
        grep -qxF "$ip" <<< "$mine" && continue
        if base64 -w0 < "$KEY" | ssh -i /root/.ssh/it-factory-servers -o IdentitiesOnly=yes -o UserKnownHostsFile=/root/.ssh/known_hosts -o StrictHostKeyChecking=yes \
             -o BatchMode=yes -o ConnectTimeout=10 "${HA_USER:-sysadmin}@$ip" "sudo -n /usr/local/sbin/it-factory-ha remote-vault-key" ; then
          echo "Vault key:   given to $ip"
        else
          echo "Vault key:   NOT given to $ip (it did not answer, or runs a version before 2.4b). Run this again later." >&2
        fi
      done
    fi
    echo "Now, on each full server: sudo docker compose up -d --force-recreate app"
    echo "Then Maintenance, Keys shows every server with the same key id, and Give the vault its own key can run."
    ;;
  --show)
    [ -s "$KEY" ] || die "No vault key on this server ($KEY)."
    echo "Vault key id: $(key_id "$KEY")"
    ;;
  *) sed -n '2,8p' "$0"; exit 1;;
esac
