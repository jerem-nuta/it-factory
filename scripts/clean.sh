#!/usr/bin/env bash
# Takes IT Factory off this server, to install it again from the start (Jerem, 18 December 15:29). The database goes: for good.
#
# Removed: the containers, volumes (the database), networks and images of the Compose project it-factory;
#   /opt/it-factory (code, .env, backups); /etc/it-factory but the two things kept below (the master key goes);
#   the updater, logs and backup services; the moving address (Keepalived stopped, its settings removed); the firewall
#   chain of Flow logs; and what high availability, standby copies and a read-only server added.
# Kept: Docker, its settings and /data; all of /root/.ssh (the Git key and GitHub's host key); the public line of your
#   signing key (/etc/it-factory/update-signers); the Rocky Linux tuning and its backups (/etc/it-factory/tuning-backup);
#   the other images (python, postgres...), so the next build is faster; the preparation of the VM (cloud-init); the
#   Keepalived package; and your mirrors of .env, copied to /root/it-factory-mirrors.env.
#
#   sudo bash scripts/clean.sh --dry-run   shows what goes and what stays, changes nothing
#   sudo bash scripts/clean.sh             shows it, asks for the name of this server, cleans
# Run it from /opt/it-factory or from a copy elsewhere: it goes on when its own folder is removed.
set -euo pipefail

R=${ITF_CLEAN_ROOT:-} # tests only: a folder that stands for /
P=it-factory          # the Compose project
DRY=no
case "${1:-}" in
  --dry-run) DRY=yes ;;
  "") ;;
  *) echo "Usage: sudo bash $0 [--dry-run]" >&2; exit 2 ;;
esac
[ "$(id -u)" -eq 0 ] || { echo "Run it with sudo." >&2; exit 1; }

have() { command -v "$1" > /dev/null 2>&1; }
say() { printf '%s\n' "$*" 2> /dev/null || true; } # goes on if the window closes
list() { local x; for x in "$@"; do say "    $x"; done; }

# ---------- What is there

NAME=$(hostname -s)
ENV=$R/opt/it-factory/.env
VERSION=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$R/opt/it-factory/itfactory/__init__.py" 2> /dev/null || true)
HOST=$(sed -n 's/^ITFACTORY_HOST=//p' "$ENV" 2> /dev/null | head -1 || true)
VIP=$(sed -n 's/^VIP=//p' "$R/etc/it-factory/vip.conf" 2> /dev/null | head -1 || true)
[ -n "$VIP" ] || VIP=$(sed -n 's/^ITFACTORY_VIP=//p' "$ENV" 2> /dev/null | head -1 || true)
ORIGIN=$(git -C "$R/opt/it-factory" config --get remote.origin.url 2> /dev/null || true) # as written, without insteadOf
ORIGIN=${ORIGIN:-git@github.com:jerem-nuta/it-factory.git}
MIRRORS=$(grep -E '^(PIP_INDEX_URL|BASE_IMAGE|POSTGRES_IMAGE|ETCD_IMAGE|PROMETHEUS_IMAGE|GRAFANA_IMAGE)=.' "$ENV" 2> /dev/null || true)
BACKUPS=$({ find "$R/opt/it-factory/backups" -type f 2> /dev/null || true; } | wc -l)
TUNED=no
if [ -d "$R/etc/it-factory/tuning-backup" ]; then TUNED=yes; fi

DOCKER=absent
if have docker; then
  DOCKER=down
  if docker info > /dev/null 2>&1; then DOCKER=up; fi
fi

findall() { # fills what belongs to IT Factory, and TOTAL
  CONTAINERS=() VOLUMES=() NETWORKS=() IMAGES=() OTHERS=() FILES=() UNITS=()
  if [ "$DOCKER" = up ]; then
    mapfile -t CONTAINERS < <({ docker ps -a --filter "label=com.docker.compose.project=$P" --format '{{.Names}}'
      docker ps -a --filter "name=^$P" --format '{{.Names}}'; } | sort -u)
    mapfile -t VOLUMES < <({ docker volume ls -q --filter "label=com.docker.compose.project=$P"
      docker volume ls -q | grep -E "^${P}_" || true; } | sort -u)
    mapfile -t NETWORKS < <({ docker network ls --filter "label=com.docker.compose.project=$P" --format '{{.Name}}'
      docker network ls --format '{{.Name}}' | grep -E "^${P}_" || true; } | sort -u)
    mapfile -t IMAGES < <(docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "(^|/)${P}[a-z0-9_.-]*:" | sort -u || true)
    mapfile -t OTHERS < <(docker images --format '{{.Repository}}:{{.Tag}}' | grep -vE "(^|/)${P}[a-z0-9_.-]*:|^<none>" | sort -u || true)
  fi
  local f
  if [ -e "$R/opt/it-factory" ]; then FILES+=(/opt/it-factory); fi
  if [ -d "$R/etc/it-factory" ]; then # all of it but the two kept
    while IFS= read -r -d '' f; do FILES+=("${f#"$R"}"); done < <(find "$R/etc/it-factory" -mindepth 1 -maxdepth 1 \
      ! -name update-signers ! -name tuning-backup -print0 | sort -z)
  fi
  for f in /etc/it-factory-ha /etc/it-factory-replication /var/lib/it-factory-updates /var/lib/it-factory-standby \
    /run/it-factory-ha /usr/local/sbin/it-factory-updater /usr/local/sbin/it-factory-ha /usr/local/libexec/it-factory-vip-check \
    /etc/sudoers.d/it-factory /etc/sudoers.d/it-factory.new /etc/sudoers.d/it-factory-standby /etc/tmpfiles.d/it-factory-ha.conf \
    /etc/sysctl.d/91-it-factory-vip.conf /etc/sysctl.d/90-it-factory-ro.conf /etc/security/limits.d/90-it-factory-ro.conf \
    /etc/systemd/coredump.conf.d/it-factory.conf /etc/prometheus/it-factory-ca.pem /etc/prometheus/it-factory.token; do
    if [ -e "$R$f" ] || [ -L "$R$f" ]; then FILES+=("$f"); fi
  done
  while IFS= read -r -d '' f; do UNITS+=("${f##*/}"); FILES+=("${f#"$R"}"); done < <(find "$R/etc/systemd/system" -maxdepth 1 \
    -type f -name 'it-factory-*' \( -name '*.service' -o -name '*.path' -o -name '*.timer' \) -print0 2> /dev/null | sort -z)
  KEEPALIVED=no # only the settings IT Factory wrote
  if grep -qs 'Written by IT Factory' "$R/etc/keepalived/keepalived.conf"; then KEEPALIVED=yes; FILES+=(/etc/keepalived/keepalived.conf); fi
  FLOWCHAIN=no
  if have iptables && iptables -nL IT-FACTORY-FLOWS > /dev/null 2>&1; then FLOWCHAIN=yes; fi
  STANDBY_USER=no
  if id it-factory-standby > /dev/null 2>&1; then STANDBY_USER=yes; fi
  TOTAL=$((${#CONTAINERS[@]} + ${#VOLUMES[@]} + ${#NETWORKS[@]} + ${#IMAGES[@]} + ${#FILES[@]}))
  if [ "$FLOWCHAIN" = yes ]; then TOTAL=$((TOTAL + 1)); fi
  if [ "$STANDBY_USER" = yes ]; then TOTAL=$((TOTAL + 1)); fi
}
findall
BACKUP_TIMER=no
for u in "${UNITS[@]}"; do if [ "$u" = it-factory-backup.timer ]; then BACKUP_TIMER=yes; fi; done

# An SSH session through the moving address closes when IT Factory stops answering (Keepalived drops the address)
VIA_VIP=0
if [ -n "$VIP" ] && have ss; then
  VIA_VIP=$({ ss -Htnp state established 2> /dev/null || true; } | awk -v a="$VIP:" -v b="[::ffff:$VIP]:" \
    '(index($3, a) == 1 || index($3, b) == 1) && /sshd/ { n++ } END { print n + 0 }')
fi
OWN=$(hostname -I 2> /dev/null | tr ' ' '\n' | grep -vxF -e "$VIP" -e '' | head -1 || true)

# ---------- The plan

if [ "$TOTAL" -eq 0 ] && [ "$KEEPALIVED" = no ]; then
  say "Nothing of IT Factory is left on $NAME."
  exit 0
fi
say "IT Factory${VERSION:+ $VERSION} on $NAME${HOST:+, $HOST}${VIP:+, moving address $VIP}"
say ""
say "To remove:"
if [ ${#CONTAINERS[@]} -gt 0 ]; then say "  Containers:"; list "${CONTAINERS[@]}"; fi
if [ ${#VOLUMES[@]} -gt 0 ]; then say "  Volumes (the database is in them):"; list "${VOLUMES[@]}"; fi
if [ ${#NETWORKS[@]} -gt 0 ]; then say "  Networks:"; list "${NETWORKS[@]}"; fi
if [ ${#IMAGES[@]} -gt 0 ]; then say "  Images:"; list "${IMAGES[@]}"; fi
if [ "$KEEPALIVED" = yes ]; then say "  The moving address: Keepalived stopped, its settings removed."; fi
if [ ${#UNITS[@]} -gt 0 ]; then say "  Services:"; list "${UNITS[@]}"; fi
if [ "$FLOWCHAIN" = yes ]; then say "  The firewall chain of Flow logs (IT-FACTORY-FLOWS)."; fi
if [ "$STANDBY_USER" = yes ]; then say "  The user it-factory-standby."; fi
if [ ${#FILES[@]} -gt 0 ]; then
  say "  Files and folders:"
  for f in "${FILES[@]}"; do
    case "$f" in
      /opt/it-factory) say "    /opt/it-factory (the code, .env and $BACKUPS backup files)" ;;
      /etc/it-factory/master.key) say "    /etc/it-factory/master.key (a new one is made when you install again)" ;;
      *) say "    $f" ;;
    esac
  done
fi
say ""
say "To keep:"
case "$DOCKER" in
  up) say "  Docker and its settings, its data in $(docker info -f '{{.DockerRootDir}}' 2> /dev/null || echo ?)." ;;
  down) say "  Docker and its settings." ;;
esac
if [ -d "$R/data" ]; then say "  /data ($(df -h --output=avail "$R/data" 2> /dev/null | tail -1 | tr -d ' ') free)."; fi
if [ -f "$R/root/.ssh/it-factory" ]; then
  say "  All of /root/.ssh. The Git key: $(ssh-keygen -lf "$R/root/.ssh/it-factory" 2> /dev/null | cut -d' ' -f2 || echo /root/.ssh/it-factory)"
else
  say "  All of /root/.ssh. No Git key in it (/root/.ssh/it-factory): DEPLOYMENT step 2.3 makes one."
fi
if ssh-keygen -F github.com -f "$R/root/.ssh/known_hosts" > /dev/null 2>&1; then say "  GitHub's host key, in /root/.ssh/known_hosts."; fi
if [ -s "$R/etc/it-factory/update-signers" ]; then say "  Your signing key's public line: /etc/it-factory/update-signers."; fi
if [ "$TUNED" = yes ]; then say "  The Rocky Linux tuning, and its backups in /etc/it-factory/tuning-backup."; fi
if [ ${#OTHERS[@]} -gt 0 ]; then say "  The other images: ${OTHERS[*]}."; fi
if [ -n "$MIRRORS" ]; then say "  Your mirrors in .env ($(printf '%s\n' "$MIRRORS" | cut -d= -f1 | paste -sd' ')), copied to /root/it-factory-mirrors.env."; fi
say ""

STOP=""
if [ "$DOCKER" = down ]; then STOP="Docker does not answer: start it with sudo systemctl start docker, then run this again."; fi
if [ "$VIA_VIP" -gt 0 ]; then
  STOP="An SSH session uses the moving address $VIP: it closes when IT Factory stops. Connect to the address of the server itself${OWN:+ ($OWN)}, close the other session, and run this again."
fi
if [ "$DRY" = yes ]; then
  if [ -n "$STOP" ]; then say "Before the real run: $STOP"; fi
  say "Dry run: nothing was changed."
  exit 0
fi
if [ -n "$STOP" ]; then say "$STOP Nothing was changed."; exit 1; fi

read -rp "This is for good, the database too. Type the name of this server ($NAME) to go on, or press Enter to stop: " ANSWER || ANSWER=""
ANSWER=${ANSWER//[[:space:]]/}
if [ "$ANSWER" != "$NAME" ]; then say "Nothing was changed."; exit 1; fi

# ---------- Clean

cd / # its own folder is removed below
trap '' HUP PIPE # from here, it finishes even if the window closes
say "Stopping the services."
for u in "${UNITS[@]}"; do systemctl disable --now "$u" > /dev/null 2>&1 || true; done
if [ "$KEEPALIVED" = yes ]; then systemctl disable --now keepalived > /dev/null 2>&1 || true; fi

if [ "$DOCKER" = up ]; then
  say "Removing the containers, volumes, networks and images of IT Factory."
  if [ ${#CONTAINERS[@]} -gt 0 ]; then docker rm -f "${CONTAINERS[@]}" > /dev/null 2>&1 || true; fi
  if [ ${#VOLUMES[@]} -gt 0 ]; then docker volume rm -f "${VOLUMES[@]}" > /dev/null 2>&1 || true; fi
  for n in "${NETWORKS[@]}"; do docker network rm "$n" > /dev/null 2>&1 || true; done
  if [ ${#IMAGES[@]} -gt 0 ]; then docker rmi -f "${IMAGES[@]}" > /dev/null 2>&1 || true; fi
fi

if [ "$FLOWCHAIN" = yes ]; then
  say "Removing the firewall chain of Flow logs."
  while read -r -a rule; do
    if [ ${#rule[@]} -gt 1 ]; then iptables "${rule[@]/#-A/-D}" > /dev/null 2>&1 || true; fi
  done < <(iptables -S DOCKER-USER 2> /dev/null | grep -- '-j IT-FACTORY-FLOWS' || true)
  iptables -F IT-FACTORY-FLOWS > /dev/null 2>&1 || true
  iptables -X IT-FACTORY-FLOWS > /dev/null 2>&1 || true
fi
if [ "$STANDBY_USER" = yes ]; then userdel -r it-factory-standby > /dev/null 2>&1 || true; fi

if [ -n "$MIRRORS" ]; then (umask 077 && printf '%s\n' "$MIRRORS" > "$R/root/it-factory-mirrors.env"); fi
say "Removing the files."
for f in "${FILES[@]}"; do
  case "$f" in /?*) rm -rf -- "$R$f" ;; esac
done
find "$R/etc/systemd/system" -path '*.wants/it-factory-*' -type l -delete 2> /dev/null || true
systemctl daemon-reload > /dev/null 2>&1 || true

# ---------- Then

findall
if [ "$TOTAL" -gt 0 ]; then
  say ""
  say "Still there. Run this again; if it is still there, it needs a look by hand:"
  list "${CONTAINERS[@]}" "${VOLUMES[@]}" "${NETWORKS[@]}" "${IMAGES[@]}" "${FILES[@]}"
  if [ "$FLOWCHAIN" = yes ]; then list "the firewall chain IT-FACTORY-FLOWS"; fi
  if [ "$STANDBY_USER" = yes ]; then list "the user it-factory-standby"; fi
  exit 1
fi

redeploy() { # the lines to install it again
  echo "To install IT Factory again on $NAME: paste these lines one by one (DEPLOYMENT, steps 3 to 6)."
  echo ""
  echo "cd ~"
  echo "sudo git -c core.sshCommand='ssh -i /root/.ssh/it-factory' clone $ORIGIN /opt/it-factory"
  echo "cd /opt/it-factory"
  echo "sudo git config core.sshCommand 'ssh -i /root/.ssh/it-factory'"
  echo "sudo git describe --tags    # the version that comes: an older one? push the new one from your PC first, then: sudo git pull --ff-only --tags"
  echo "sudo bash scripts/setup.sh    # it asks the name${HOST:+ ($HOST)}, then the moving address${VIP:+ ($VIP)}"
  echo "sudo cat /etc/it-factory/master.key    # the new master key: copy it from the screen to a safe place, never into a chat"
  if [ -n "$MIRRORS" ]; then echo "sudo cat /root/it-factory-mirrors.env | sudo tee -a .env    # your mirrors, before the build"; fi
  echo "sudo docker compose up -d --build"
  echo "sudo bash scripts/install-updater.sh"
  echo "sleep 30; sudo bash scripts/check.sh"
  echo "sudo bash scripts/ha.sh status"
  if [ "$TUNED" = yes ]; then
    echo "sudo bash scripts/tune-rocky.sh db    # the tuning of the database went with the data"
    echo "sudo docker compose up -d db && sudo docker compose restart db app"
  fi
  echo "sudo docker compose exec app python -m itfactory set-emergency-password    # shown once: save it"
  echo ""
  if [ "$BACKUP_TIMER" = yes ]; then
    echo "Then DEPLOYMENT from step 6.2 on, as the first time, with step 9 again (the nightly backup went too)."
  else
    echo "Then DEPLOYMENT from step 6.2 on, as the first time."
  fi
}

say ""
say "IT Factory is gone from $NAME."
say ""
redeploy 2> /dev/null || true
USER_HOME=$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6 || true)
NOTE=${USER_HOME:-/root}/it-factory-redeploy.txt
if redeploy > "$R$NOTE" 2> /dev/null; then
  if [ -n "${SUDO_USER:-}" ]; then chown "$SUDO_USER": "$R$NOTE" 2> /dev/null || true; fi
  say ""
  say "These lines are kept in $NOTE."
fi
