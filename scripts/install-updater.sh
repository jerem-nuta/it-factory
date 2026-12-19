#!/usr/bin/env bash
# Install the updater service, once, so that admins can install signed updates in Administration, Updates.
#   sudo bash scripts/install-updater.sh
# Before: put the public part of your signing key in /etc/it-factory/update-signers (DEPLOYMENT.md, "Install updates from the browser").
# Running it again is safe. To remove it: sudo bash scripts/install-updater.sh --remove
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "Run it with sudo." >&2; exit 1; }
U=/var/lib/it-factory-updates
if [ "${1:-}" = --remove ]; then
  systemctl disable --now it-factory-updater.path it-factory-logs.path 2>/dev/null || true
  rm -f /etc/systemd/system/it-factory-updater.path /etc/systemd/system/it-factory-updater.service /usr/local/sbin/it-factory-updater /etc/it-factory/updater.conf
  rm -f /etc/systemd/system/it-factory-logs.path /etc/systemd/system/it-factory-logs.service
  systemctl daemon-reload
  echo "The updater is removed. $U and /etc/it-factory/update-signers are kept."
  exit 0
fi
command -v python3 >/dev/null || dnf install -y python3
command -v ssh-keygen >/dev/null || dnf install -y openssh-clients
# The folder IT Factory shares with the updater: IT Factory (user 10001) writes inbox and requests, only root writes the answers.
install -d -m 755 -o root -g root "$U"
install -d -m 750 -o 10001 -g 10001 "$U/inbox" "$U/requests"
install -d -m 755 -o root -g root "$U/status"
# 2.3b: Maintenance, Logs. IT Factory leaves its request in logs/requests; the zip, made by root, is readable by IT Factory only.
install -d -m 750 -o root -g 10001 "$U/logs"
install -d -m 750 -o 10001 -g 10001 "$U/logs/requests"
chcon -R -t container_file_t "$U" 2>/dev/null || true
# 2.3b: the one-shot secrets of Deployment and recovery (a typed password, the servers' key), in memory only (tmpfs /run):
# IT Factory writes one, ha.sh reads and removes it. Made again at each start of the server.
echo 'd /run/it-factory-ha 0700 10001 10001 -' > /etc/tmpfiles.d/it-factory-ha.conf
systemd-tmpfiles --create /etc/tmpfiles.d/it-factory-ha.conf
chcon -t container_file_t /run/it-factory-ha 2>/dev/null || true
install -d -m 700 /etc/it-factory
touch /etc/it-factory/update-signers
chown root:root /etc/it-factory/update-signers
chmod 644 /etc/it-factory/update-signers
install -m 700 -o root -g root scripts/updater.py /usr/local/sbin/it-factory-updater
cat > /etc/it-factory/updater.conf <<EOF
# Read by /usr/local/sbin/it-factory-updater
app_dir=$PWD
updates_dir=$U
signers=/etc/it-factory/update-signers
EOF
chmod 600 /etc/it-factory/updater.conf
cat > /etc/systemd/system/it-factory-updater.service <<'EOF'
[Unit]
Description=IT Factory updater: installs the signed updates chosen in Maintenance, Updates, turns the add-ons on or off, and adds or removes the servers of IT Factory
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/it-factory-updater
TimeoutStartSec=160min
EOF
cat > /etc/systemd/system/it-factory-updater.path <<EOF
[Unit]
Description=IT Factory updater: waits for a request from IT Factory
[Path]
PathExistsGlob=$U/requests/*.json
[Install]
WantedBy=multi-user.target
EOF
# 2.3b: the logs service, the same program with --logs, apart from the updater: a zip of logs can be made while an update
# or an op of Deployment and recovery runs, which is when it is needed most.
cat > /etc/systemd/system/it-factory-logs.service <<'EOF'
[Unit]
Description=IT Factory logs: makes the zip of logs asked in Maintenance, Logs (passwords, keys and tokens masked)
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/it-factory-updater --logs
TimeoutStartSec=35min
EOF
cat > /etc/systemd/system/it-factory-logs.path <<EOF
[Unit]
Description=IT Factory logs: waits for a request from Maintenance, Logs
[Path]
PathExistsGlob=$U/logs/requests/*.json
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now it-factory-updater.path it-factory-logs.path
/usr/bin/python3 /usr/local/sbin/it-factory-updater
# IT Factory gets the shared folder, if it did not have it yet. 2.5e: only where it runs: a new server that waits for its database must not start one of its own
if [ -n "$(docker compose ps -q app 2>/dev/null)" ]; then docker compose up -d >/dev/null; fi
if [ ! -s /etc/it-factory/update-signers ]; then
  echo "Installed, but no key may sign updates yet. Add yours in /etc/it-factory/update-signers (see DEPLOYMENT.md), then run this again."
  exit 1
fi
echo "Ready. Keys that may sign updates:"
cut -d' ' -f1 /etc/it-factory/update-signers | sed 's/^/  /'
