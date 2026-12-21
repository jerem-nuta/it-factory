#!/bin/bash
# 2.6d: the red button, from the console of the server. As root, in /opt/it-factory:
#   sudo bash scripts/red.sh status   closed by the red team or not (never the reason)
#   sudo bash scripts/red.sh open     the last way to open IT Factory again, when no member of the red team can sign in
# Each use is written in Activity and sent to syslog. The red team opens it from its page: two members, each with a phone code.
set -euo pipefail
cd "$(dirname "$0")/.."
[ "$(id -u)" = 0 ] || { echo "Run it as root: sudo bash scripts/red.sh ${1:-status}"; exit 1; }
case "${1:-status}" in
  status) docker compose exec -T app python -m itfactory red-status ;;
  open)
    echo "This opens IT Factory for everybody, without the red team."
    read -rp "Type OPEN to go on: " ANSWER
    [ "$ANSWER" = OPEN ] || { echo "Nothing changed."; exit 1; }
    docker compose exec -T app python -m itfactory red-open
    logger -t it-factory "red.sh open: IT Factory opened again on the console by $(logname 2>/dev/null || echo root)" || true ;;
  *) echo "Use: sudo bash scripts/red.sh status|open"; exit 1 ;;
esac
