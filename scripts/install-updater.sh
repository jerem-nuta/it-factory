#!/usr/bin/env bash
# Install the updater service, once, so that admins can install signed updates in Administration, Updates.
#   sudo bash scripts/install-updater.sh
# Before: put the public part of your signing key in /etc/adminbox/update-signers (DEPLOYMENT.md, "Install updates from the browser").
# Running it again is safe. To remove it: sudo bash scripts/install-updater.sh --remove
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "Run it with sudo." >&2; exit 1; }
U=/var/lib/adminbox-updates
if [ "${1:-}" = --remove ]; then
  systemctl disable --now adminbox-updater.path 2>/dev/null || true
  rm -f /etc/systemd/system/adminbox-updater.path /etc/systemd/system/adminbox-updater.service /usr/local/sbin/adminbox-updater /etc/adminbox/updater.conf
  systemctl daemon-reload
  echo "The updater is removed. $U and /etc/adminbox/update-signers are kept."
  exit 0
fi
command -v python3 >/dev/null || dnf install -y python3
command -v ssh-keygen >/dev/null || dnf install -y openssh-clients
# The folder Adminbox shares with the updater: Adminbox (user 10001) writes inbox and requests, only root writes the answers.
install -d -m 755 -o root -g root "$U"
install -d -m 750 -o 10001 -g 10001 "$U/inbox" "$U/requests"
install -d -m 755 -o root -g root "$U/status"
chcon -R -t container_file_t "$U" 2>/dev/null || true
install -d -m 700 /etc/adminbox
touch /etc/adminbox/update-signers
chown root:root /etc/adminbox/update-signers
chmod 644 /etc/adminbox/update-signers
install -m 700 -o root -g root scripts/updater.py /usr/local/sbin/adminbox-updater
cat > /etc/adminbox/updater.conf <<EOF
# Read by /usr/local/sbin/adminbox-updater
app_dir=$PWD
updates_dir=$U
signers=/etc/adminbox/update-signers
EOF
chmod 600 /etc/adminbox/updater.conf
cat > /etc/systemd/system/adminbox-updater.service <<'EOF'
[Unit]
Description=Adminbox updater: installs the signed updates chosen in Administration, Updates
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 /usr/local/sbin/adminbox-updater
TimeoutStartSec=30min
EOF
cat > /etc/systemd/system/adminbox-updater.path <<EOF
[Unit]
Description=Adminbox updater: waits for a request from Adminbox
[Path]
PathExistsGlob=$U/requests/*.json
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now adminbox-updater.path
/usr/bin/python3 /usr/local/sbin/adminbox-updater
docker compose up -d >/dev/null   # gives Adminbox the shared folder, if it did not have it yet
if [ ! -s /etc/adminbox/update-signers ]; then
  echo "Installed, but no key may sign updates yet. Add yours in /etc/adminbox/update-signers (see DEPLOYMENT.md), then run this again."
  exit 1
fi
echo "Ready. Keys that may sign updates:"
cut -d' ' -f1 /etc/adminbox/update-signers | sed 's/^/  /'
