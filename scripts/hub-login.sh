#!/usr/bin/env bash
# This server signs in to Docker Hub with the account of Administration, Software library (2.7b), for the images of IT Factory itself.
# Run by the updater, with the account in a one-shot file (user on the first line, token on the second), removed by the updater at its end.
#   sudo bash scripts/hub-login.sh out     signs out
set -euo pipefail
if [ "${1:-}" = out ]; then docker logout > /dev/null; echo "This server is signed out of Docker Hub."; exit 0; fi
F=${RUN_FILE:?the updater runs this script}
U=$(sed -n 1p "$F")
sed -n 2p "$F" | tr -d '\n' | docker login --username "$U" --password-stdin 2>&1 | grep -iv "warning\|credential\|configure\|^$" || true
docker system info --format '{{.IndexServerAddress}}' > /dev/null
grep -q "index.docker.io" "${DOCKER_CONFIG:-$HOME/.docker}/config.json" 2> /dev/null || { echo "Docker Hub refused this account, or this server does not reach it." >&2; exit 1; }
chmod 600 "${DOCKER_CONFIG:-$HOME/.docker}/config.json"
echo "This server signs in to Docker Hub as $U."
