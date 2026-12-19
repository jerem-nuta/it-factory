#!/usr/bin/env bash
# Standby from backups (2.0: designs 1 and 3, DEPLOYMENT.md Part 5). Server A sends each backup to server B over SSH;
# B checks it and restores it (its IT Factory stopped), or only keeps it when B is already a streaming replica.
#
#   On server B, first:            sudo bash scripts/standby.sh receiver
#   On server A, then:             sudo bash scripts/standby.sh sender
#   On server A, at each timer:    scripts/standby.sh send          (or now: sudo bash scripts/standby.sh send)
#   On either:                     sudo bash scripts/standby.sh status
#   On server B, when A is lost:   sudo bash scripts/standby.sh failover   (also for a streaming replica)
#   On server A, to stop sending:  sudo bash scripts/standby.sh off
set -euo pipefail
cd "$(dirname "$0")/.."
CONF=/etc/it-factory/standby.conf
KEY=/root/.ssh/it-factory-standby
KNOWN=/etc/it-factory/standby_known_hosts
HOME_B=/var/lib/it-factory-standby
OVR=/etc/it-factory/compose-standby.yml
die() { echo "$*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "Run it with sudo."
[ -f .env ] || die "Run scripts/setup.sh first."
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
set_env() { if grep -qE "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
add_file() { local cur; cur=$(get COMPOSE_FILE); cur=${cur:-docker-compose.yml}; [[ ":$cur:" == *":$1:"* ]] || set_env COMPOSE_FILE "$cur:$1"; }
conf() { grep -E "^$1=" "$CONF" 2>/dev/null | tail -1 | cut -d= -f2- || true; }
streaming_role() { cat /etc/it-factory/replication/role 2>/dev/null || true; }

receiver() {
  [ -s /etc/it-factory/master.key ] || die "Put the master key of server A in /etc/it-factory/master.key first: the copies need it (DEPLOYMENT.md, Migration 2, step 2)."
  [ -s /etc/it-factory/vault/vault.key ] || echo "If the vault of server A has its own key (Maintenance, Keys), put it in /etc/it-factory/vault/vault.key too (2.4b)."
  [[ ",$(get COMPOSE_PROFILES)," == *",builtin-db,"* ]] || die "Server B uses the built-in database: COMPOSE_PROFILES=builtin-db in .env."
  if [ "$(streaming_role)" = standby ]; then
    MODE=keep
    echo "This server is already a streaming replica of server A: the copies are kept here as files, a second safety net."
  else
    read -rp "Restore each copy as it comes (r), or only keep the files (k)? [r]: " M
    [ "${M:-r}" = k ] && MODE=keep || MODE=restore
  fi
  read -rp "Paste the line printed by 'standby.sh sender' on server A (it starts with ssh-ed25519): " LINE
  [[ "$LINE" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ [^\"]*)?$ ]] || die "This is not the line printed on server A."
  id it-factory-standby >/dev/null 2>&1 || useradd --system --home-dir "$HOME_B" --create-home --shell /bin/sh it-factory-standby
  install -d -m 700 -o it-factory-standby "$HOME_B/.ssh"
  install -d -m 700 -o root "$HOME_B/copies"
  # The key of server A can do one thing only: hand a copy to this script. No shell, no forwarding.
  echo "restrict,command=\"sudo /usr/bin/bash $PWD/scripts/standby.sh receive\" $LINE" > "$HOME_B/.ssh/authorized_keys"
  chown it-factory-standby "$HOME_B/.ssh/authorized_keys"
  chmod 600 "$HOME_B/.ssh/authorized_keys"
  echo "it-factory-standby ALL=(root) NOPASSWD: /usr/bin/bash $PWD/scripts/standby.sh receive" > /etc/sudoers.d/it-factory-standby
  chmod 440 /etc/sudoers.d/it-factory-standby
  visudo -cf /etc/sudoers.d/it-factory-standby >/dev/null || { rm -f /etc/sudoers.d/it-factory-standby; die "The sudo rule could not be written."; }
  printf 'ROLE=receiver\nMODE=%s\n' "$MODE" > "$CONF"
  if [ "$MODE" = restore ]; then
    cat > "$OVR" <<'EOF'
# Written by scripts/standby.sh receiver: IT Factory stays stopped on server B until a failover.
services:
  app:
    profiles: [promoted]
EOF
    add_file "$OVR"
    docker compose stop app >/dev/null 2>&1 || true
    docker compose up -d db
  fi
  echo
  echo "Server B is ready. On server A, when 'standby.sh sender' shows the key of this server, it must be:"
  ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
}

receive() {  # on server B, run by the key of server A: the copy comes on standard input
  MODE=$(conf MODE)
  D="$HOME_B/copies"
  F="$D/it-factory-$(date +%Y-%m-%d-%H%M%S).dump"
  umask 077
  head -c 20000000000 > "$F.part"   # at most 20 GB
  [ -s "$F.part" ] || { rm -f "$F.part"; echo "FAILED: nothing was received."; exit 1; }
  docker compose exec -T db pg_restore --list < "$F.part" > /dev/null 2>&1 || { rm -f "$F.part"; echo "FAILED: this is not a copy made by scripts/backup.sh."; exit 1; }
  mv "$F.part" "$F"
  WHAT=kept
  if [ "$MODE" = restore ] && [ "$(streaming_role)" != standby ]; then
    # Into a new database first: if anything fails, the last good copy stays in place.
    db() { docker compose exec -T db "$@"; }
    docker compose stop app > /dev/null 2>&1 || true
    db dropdb -U itfactory --if-exists --force itfactory_new
    db createdb -U itfactory itfactory_new
    if ! db pg_restore -U itfactory -d itfactory_new --no-owner --exit-on-error < "$F" > /dev/null 2>&1; then
      db dropdb -U itfactory --if-exists --force itfactory_new
      echo "FAILED: $(basename "$F") could not be restored; the previous copy stays."
      exit 1
    fi
    db psql -U itfactory -d postgres -v ON_ERROR_STOP=1 -q \
      -c "DROP DATABASE IF EXISTS itfactory_old WITH (FORCE)" -c "ALTER DATABASE itfactory RENAME TO itfactory_old" \
      -c "ALTER DATABASE itfactory_new RENAME TO itfactory" -c "DROP DATABASE itfactory_old WITH (FORCE)"
    WHAT=restored
  fi
  find "$D" -maxdepth 1 -name 'it-factory-*.dump' -printf '%T@ %p\n' | sort -rn | awk 'NR > 7 { print $2 }' | xargs -r rm -f --
  echo "OK $WHAT $(basename "$F") ($(stat -c %s "$F") bytes) on $(hostname -f 2>/dev/null || hostname)"
}

sender() {
  read -rp "Address of server B (its name or IP address): " B
  [[ "$B" =~ ^[A-Za-z0-9.-]+$ ]] || die "$B is not a name or an address."
  install -d -m 700 /root/.ssh
  [ -s "$KEY" ] || ssh-keygen -t ed25519 -N '' -C "it-factory-standby@$(hostname -s)" -f "$KEY" -q
  echo "On server B, run:  sudo bash scripts/standby.sh receiver"
  echo "and paste this line when it asks:"
  echo
  cat "$KEY.pub"
  echo
  read -rp "Press Enter once server B is ready... " _
  ssh-keyscan -t ed25519 "$B" 2> /dev/null > "$KNOWN.new" || true
  [ -s "$KNOWN.new" ] || die "Server B does not answer on SSH (port 22)."
  echo "The key of server B is:"
  ssh-keygen -lf "$KNOWN.new"
  read -rp "Is it the one server B showed? Type yes: " OK
  [ "$OK" = yes ] || { rm -f "$KNOWN.new"; die "Stopped: the key differs, or was not checked."; }
  mv "$KNOWN.new" "$KNOWN"
  read -rp "Send a copy every how many hours? (1 to 24) [1]: " H
  H=${H:-1}
  [[ "$H" =~ ^([1-9]|1[0-9]|2[0-4])$ ]] || die "Give a number from 1 to 24."
  printf 'ROLE=sender\nHOST=%s\nEVERY=%s\n' "$B" "$H" > "$CONF"
  cat > /etc/systemd/system/it-factory-standby.service <<EOF
[Unit]
Description=IT Factory: send a copy to the standby server $B
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/bash $PWD/scripts/standby.sh send
EOF
  cat > /etc/systemd/system/it-factory-standby.timer <<EOF
[Unit]
Description=IT Factory: a copy to the standby server every $H hour(s)
[Timer]
OnCalendar=*-*-* 00/$H:20:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
  systemctl daemon-reload
  systemctl enable --now it-factory-standby.timer > /dev/null
  echo "Sending the first copy now..."
  send
}

note() { docker compose exec -T app python -m itfactory standby-note --to "$(conf HOST)" "$@" > /dev/null 2>&1 || true; }

send() {
  [ "$(conf ROLE)" = sender ] || die "Run 'standby.sh sender' first."
  B=$(conf HOST)
  OUT=$(KEEP="${KEEP:-14}" bash scripts/backup.sh)
  F=$(echo "$OUT" | sed -n 's/^Saved: \(.*\) ([0-9]* bytes)$/\1/p')
  [ -s "$F" ] || { note --detail "the backup failed: $OUT"; die "The backup failed: $OUT"; }
  R=$(ssh -i "$KEY" -o BatchMode=yes -o IdentitiesOnly=yes -o UserKnownHostsFile="$KNOWN" -o StrictHostKeyChecking=yes -o ConnectTimeout=20 \
        "it-factory-standby@$B" < "$F" 2>&1 | tail -1) || true
  if [[ "$R" == OK* ]]; then
    [[ "$R" == "OK restored"* ]] && M=restore || M=keep
    note --ok --mode "$M" --detail "${R#OK }"
    echo "$R"
  else
    note --detail "${R:-server B did not answer}"
    die "Not sent: ${R:-server B did not answer}"
  fi
}

status() {
  case "$(conf ROLE)" in
    sender)
      echo "This server sends a copy to server B ($(conf HOST)) every $(conf EVERY) hour(s)."
      systemctl list-timers it-factory-standby.timer --no-pager 2>/dev/null | sed -n 2p | sed 's/^/  next: /'
      journalctl -u it-factory-standby.service -n 3 --no-pager -o cat 2>/dev/null | sed 's/^/  /';;
    receiver)
      echo "This server is server B: it $( [ "$(conf MODE)" = restore ] && echo restores || echo keeps ) each copy of server A."
      find "$HOME_B/copies" -maxdepth 1 -name 'it-factory-*.dump' -printf '  %TY-%Tm-%Td %TH:%TM  %s bytes  %f\n' 2>/dev/null | sort -r | head -7;;
    *) echo "No standby from backups on this server.";;
  esac
  [ -n "$(streaming_role)" ] && bash scripts/replica.sh status
  return 0
}

failover() {
  echo "Failover: IT Factory starts on this server, server B, with the last data it has."
  OK=${STANDBY_YES:-}   # 2.3b: given by ha.sh (Make it the primary), once server A has stopped taking changes
  [ -n "$OK" ] || read -rp "Is server A stopped, or cut off from the network for good? IT Factory must never run on both. Type yes: " OK
  [ "$OK" = yes ] || { echo "Nothing was changed."; exit 1; }
  # 2.3: this server's IT Factory must be able to open the database it takes over (not one upgraded by a newer version)
  if ! docker compose run --rm --no-deps -T app version-check; then
    die "Install on this server the same version of IT Factory as server A had, then run the failover again. Nothing was changed."
  fi
  if [ "$(streaming_role)" = standby ]; then
    R=$(docker compose exec -T db psql -U itfactory -d itfactory -Atc "SELECT pg_promote(true, 60)")
    [ "$R" = t ] || die "The database could not be promoted: sudo docker compose logs --tail 30 db"
    echo promoted > /etc/it-factory/replication/role
    SAID="People stay signed in: the copy has their sessions."
    echo "The database of server B is now the one in use."
  fi
  P=$(get COMPOSE_PROFILES)
  [[ ",$P," == *",promoted,"* ]] || set_env COMPOSE_PROFILES "${P:+$P,}promoted"
  [ "$(conf ROLE)" = receiver ] && printf 'ROLE=promoted\nMODE=%s\n' "$(conf MODE)" > "$CONF"
  rm -f /etc/sudoers.d/it-factory-standby "$HOME_B/.ssh/authorized_keys"   # server A may not send copies any more
  docker compose up -d
  bash scripts/ha.sh promoted || true   # 2.5e: the servers of the page
  # 2.5f: the checks run as soon as IT Factory answers, no more after 30 seconds
  for _ in $(seq 1 45); do [ "$(docker compose ps --format '{{.Health}}' app 2> /dev/null)" = healthy ] && break; sleep 2; done
  # 2.5f: Restore to any minute goes on from here: its page says the backups of the bucket as they are now
  if [ -s /etc/it-factory/pitr-repo.env ]; then bash scripts/pitr.sh status > /dev/null 2>&1 || true; fi
  bash scripts/check.sh || true
  echo
  if [ -n "$(get ITFACTORY_VIP)" ]; then   # 2.5e: the name points to the moving address already, which Keepalived brings here
    echo "The moving address $(get ITFACTORY_VIP) comes to this server within seconds: nothing to change in the DNS."
  else
    echo "Now move the name $(get ITFACTORY_HOST) (DNS record, or the VIP) to this server: $(hostname -I | awk '{print $1}')."
  fi
  echo "${SAID:-Everyone signs in again.}"   # 2.5f: a copy that streams has the sessions too; the copies of backup.sh do not
  if [ -s /etc/it-factory/ha.json ]; then
    echo "When the old server comes back, its IT Factory steps aside by itself. Then: Maintenance, Deployment and recovery, Bring it back."
  else
    echo "Later, to protect this server in turn, make the old server A its standby (DEPLOYMENT.md, Part 5)."
  fi
}

off() {
  [ "$(conf ROLE)" = sender ] || die "Run it on server A."
  systemctl disable --now it-factory-standby.timer > /dev/null 2>&1 || true
  rm -f /etc/systemd/system/it-factory-standby.service /etc/systemd/system/it-factory-standby.timer "$CONF"
  systemctl daemon-reload
  echo "No more copies are sent. Server B keeps the ones it has."
}

case "${1:-}" in
  receiver) receiver;; receive) receive;; sender) sender;; send) send;; status) status;; failover) failover;; off) off;;
  *) sed -n '2,11p' "$0"; exit 1;;
esac
