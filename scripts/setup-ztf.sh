#!/usr/bin/env bash
# ZTF for cluster deployment (2.2): build the image it-factory-ztf and turn on the Compose profile "ztf".
# Administration, Add-ons runs this same script, through the updater.
#   sudo bash scripts/setup-ztf.sh          build ZTF 2.1.1 from its GitHub tag, then start it
#   sudo bash scripts/setup-ztf.sh off      stop it and take "ztf" out of COMPOSE_PROFILES (its state volume stays)
# Without Internet: set ZTF_BASE_IMAGE in .env to a copy of the ZTF runtime image kept in Harbor, such as
#   ZTF_BASE_IMAGE=naboo.emeagso2026.local/it-factory/ztf:2.1.1   (built once on a connected machine, as below)
# The ZTF container gets no Docker socket, no published port, and no master key: IT Factory gives it each job, with
# the passwords of that run, over the internal network "addons", with the token of /etc/it-factory/addons/ztf.token.
set -euo pipefail
cd "$(dirname "$0")/.."
ZTF_TAG=${ZTF_TAG:-v2.1.1}
ZTF_REPO=${ZTF_REPO:-https://github.com/nutanixdev/zerotouch-framework.git}
ADDONS=/etc/it-factory/addons

profiles() {  # COMPOSE_PROFILES in .env, with "ztf" added (on) or taken out (off)
  local now; now=$(grep -E '^COMPOSE_PROFILES=' .env | cut -d= -f2- || true)
  python3 - "$1" "$now" <<'EOF'
import sys
want, now = sys.argv[1], [p for p in sys.argv[2].split(",") if p and p != "ztf"]
print(",".join(now + (["ztf"] if want == "on" else [])))
EOF
}
set_profiles() {
  local p; p=$(profiles "$1")
  if grep -qE '^COMPOSE_PROFILES=' .env; then sed -i "s/^COMPOSE_PROFILES=.*/COMPOSE_PROFILES=$p/" .env; else echo "COMPOSE_PROFILES=$p" >> .env; fi
  echo "COMPOSE_PROFILES=$p"
}

[ -f .env ] || { echo "Run scripts/setup.sh first." >&2; exit 1; }
if [ "${1:-}" = off ]; then
  docker compose stop ztf 2> /dev/null || true
  docker compose rm -f ztf 2> /dev/null || true
  set_profiles off
  echo "ZTF is off. Its state volume (it-factory_ztf_state) is kept: clusters it made can still be destroyed after turning it on again."
  exit 0
fi

install -d -m 755 "$ADDONS"
if [ ! -s "$ADDONS/ztf.token" ]; then
  (umask 077 && head -c 32 /dev/urandom | base64 | tr -d '/+=' > "$ADDONS/ztf.token")
  echo "Token:       created ($ADDONS/ztf.token)"
fi
chown 10001:10001 "$ADDONS/ztf.token"   # read by IT Factory (user 10001)...
chmod 440 "$ADDONS/ztf.token"
setfacl -m u:1000:r "$ADDONS/ztf.token" 2> /dev/null || chmod 444 "$ADDONS/ztf.token"   # ...and by the user ztf (1000) of its container

BASE=$(grep -E '^ZTF_BASE_IMAGE=' .env | cut -d= -f2- || true)
if [ -n "$BASE" ]; then
  docker pull "$BASE"
else
  BASE="it-factory-ztf-base:${ZTF_TAG#v}"
  if ! docker image inspect "$BASE" > /dev/null 2>&1; then
    WORK=$(mktemp -d)
    trap 'rm -rf "$WORK"' EXIT
    git clone -q --depth 1 --branch "$ZTF_TAG" "$ZTF_REPO" "$WORK/ztf"
    docker build --target runtime -t "$BASE" "$WORK/ztf"
  fi
fi
IMAGE="it-factory-ztf:${ZTF_TAG#v}"
docker build --build-arg "ZTF_BASE=$BASE" -t "$IMAGE" addons/ztf
grep -qE '^ZTF_IMAGE=' .env && sed -i "s#^ZTF_IMAGE=.*#ZTF_IMAGE=$IMAGE#" .env || echo "ZTF_IMAGE=$IMAGE" >> .env
set_profiles on
docker compose up -d
for _ in $(seq 1 20); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' it-factory-ztf-1 2> /dev/null)" = healthy ] && break
  sleep 3
done
docker compose exec -T ztf python -c "import json, urllib.request; print(json.load(urllib.request.urlopen('http://127.0.0.1:8790/health', timeout=4)))"
echo "ZTF is on. In IT Factory: Administration, Cluster deployment, Check before running."
echo "To keep the image in Harbor for other servers: docker tag $BASE naboo.emeagso2026.local/it-factory/ztf:${ZTF_TAG#v} && docker push naboo.emeagso2026.local/it-factory/ztf:${ZTF_TAG#v}"
