#!/usr/bin/env bash
# 2.3b: the logs of IT Factory in one zip, for troubleshooting. Passwords, keys and tokens are masked (scripts/logs.py).
#   cd /opt/it-factory && sudo bash scripts/logs.sh               this server, the last 24 hours: the zip goes in your home folder
#   cd /opt/it-factory && sudo bash scripts/logs.sh --since 7d    1h, 24h or 7d
#   cd /opt/it-factory && sudo bash scripts/logs.sh --all         every server of Deployment and recovery, one folder each
# The same as Maintenance, Logs, for when the page does not answer.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run it with sudo: cd /opt/it-factory && sudo bash scripts/logs.sh" >&2; exit 1; }
exec python3 "$(dirname "$0")/logs.py" "$@"
