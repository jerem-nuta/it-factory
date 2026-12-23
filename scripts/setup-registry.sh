#!/usr/bin/env bash
# The container registry of IT Factory (2.7b): build its image and turn on the Compose profile "registry".
# Administration, Software library runs this same script, through the updater.
#   sudo bash scripts/setup-registry.sh          build it (zot, from its GitHub release, SHA-256 checked), then start it
#   sudo bash scripts/setup-registry.sh off      stop it and take "registry" out of COMPOSE_PROFILES (its images stay)
# Without Internet: put the program in addons/registry/zot first (https://github.com/project-zot/zot/releases, zot-linux-amd64, version below),
# or set REGISTRY_IMAGE in .env to a copy of the image kept in your Harbor.
# The registry gets no Docker socket and no key of IT Factory. IT Factory writes its settings and its accounts in /etc/it-factory/registry.
set -euo pipefail
cd "$(dirname "$0")/.."
ZOT_VERSION=2.1.24
ZOT_SHA256=7492e83683ed74ec5ca1b62217a96d0f1ed281b78d13249fabffed4d4dabb1fa
ZOT_URL=${ZOT_URL:-https://github.com/project-zot/zot/releases/download/v$ZOT_VERSION/zot-linux-amd64}
[ -f .env ] || { echo "Run scripts/setup.sh first." >&2; exit 1; }

value() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- || true; }
CONF=$(value REGISTRY_CONF_DIR); CONF=${CONF:-/etc/it-factory/registry}
set_profiles() {
  local p; p=$(python3 - "$1" "$(value COMPOSE_PROFILES)" <<'EOF'
import sys
want, now = sys.argv[1], [p for p in sys.argv[2].split(",") if p and p != "registry"]
print(",".join(now + (["registry"] if want == "on" else [])))
EOF
)
  if grep -qE '^COMPOSE_PROFILES=' .env; then sed -i "s/^COMPOSE_PROFILES=.*/COMPOSE_PROFILES=$p/" .env; else echo "COMPOSE_PROFILES=$p" >> .env; fi
  echo "COMPOSE_PROFILES=$p"
}

if [ "${1:-}" = off ]; then
  docker compose --profile registry stop registry 2> /dev/null || true
  docker compose --profile registry rm -f registry 2> /dev/null || true
  rm -f "$CONF/on"
  set_profiles off
  echo "The registry is off. Its images are kept. A cluster that takes its images here cannot add a node until it is on again."
  exit 0
fi

[ "$(uname -m)" = x86_64 ] || { echo "The registry needs a server of type x86_64." >&2; exit 1; }
install -d -m 700 -o 10001 -g 10001 "$CONF"
DIR=$(value REGISTRY_DIR)
if [ -n "$DIR" ]; then
  [ -d "$DIR" ] || { echo "The folder $DIR of REGISTRY_DIR is not there: mount its disk first." >&2; exit 1; }
  chown 10001:10001 "$DIR"; chmod 700 "$DIR"
fi
IMAGE=$(value REGISTRY_IMAGE)
if [ -n "$IMAGE" ]; then
  docker image inspect "$IMAGE" > /dev/null 2>&1 || docker pull "$IMAGE"
else
  W=$(mktemp -d)
  trap 'rm -rf "${W:?}"' EXIT
  if [ -s addons/registry/zot ]; then
    cp addons/registry/zot "$W/zot"
  else
    echo "Downloading zot $ZOT_VERSION (236 MB)"
    PROXY=$(value REGISTRY_PROXY)
    curl -fsSL ${PROXY:+--proxy "$PROXY"} --retry 3 -o "$W/zot" "$ZOT_URL" || { echo "This server cannot reach $ZOT_URL. Put the program in $PWD/addons/registry/zot, then try again." >&2; exit 1; }
  fi
  echo "$ZOT_SHA256  $W/zot" | sha256sum -c - > /dev/null 2>&1 || { echo "This program is not zot $ZOT_VERSION: its SHA-256 is $(sha256sum "$W/zot" | cut -d' ' -f1). Nothing was changed." >&2; exit 1; }
  echo "zot $ZOT_VERSION: SHA-256 checked"
  cp addons/registry/Dockerfile "$W/"
  BASE=$(value BASE_IMAGE)
  docker build -q --build-arg "BASE_IMAGE=${BASE:-python:3.13-slim}" -t "it-factory-registry:$ZOT_VERSION" -t it-factory-registry:local "$W" > /dev/null
  echo "Image it-factory-registry:$ZOT_VERSION built"
fi
touch "$CONF/on"; chown 10001:10001 "$CONF/on"   # IT Factory writes its settings from now on
set_profiles on
docker compose up -d app
echo "Waiting for IT Factory to write the settings of the registry"
for _ in $(seq 1 90); do
  [ -s "$CONF/config.json" ] && break
  docker compose exec -T app python -m itfactory registry-files > /dev/null 2>&1 || true
  sleep 2
done
[ -s "$CONF/config.json" ] || { echo "IT Factory did not write the settings of the registry: docker compose logs app" >&2; exit 1; }
docker compose up -d registry
PORT=$(value REGISTRY_PORT); PORT=${PORT:-5443}
if command -v firewall-cmd > /dev/null && firewall-cmd --state > /dev/null 2>&1; then
  firewall-cmd -q --permanent --add-port="$PORT/tcp" && firewall-cmd -q --reload && echo "Firewall: port $PORT is open"
fi
for _ in $(seq 1 30); do
  CODE=$(curl -sk --noproxy '*' -m 5 -o /dev/null -w '%{http_code}' "https://127.0.0.1:$PORT/v2/" || true)
  [ "$CODE" = 401 ] && break
  sleep 2
done
[ "$CODE" = 401 ] || { docker compose logs --tail 20 registry >&2; echo "The registry does not answer on port $PORT." >&2; exit 1; }
echo "The registry is on, port $PORT. In IT Factory: Administration, Software library, Test it."
