#!/usr/bin/env bash
# Checks a running Strongbox, without changing anything.
#   sudo bash scripts/check.sh
set -uo pipefail
cd "$(dirname "$0")/.."
BAD=0
say() { if [ "$2" = ok ]; then echo "OK      $1"; else echo "PROBLEM $1${3:+: $3}"; BAD=1; fi; }
get() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2-; }
HOST=$(get STRONGBOX_HOST); HTTP=$(get HTTP_PORT); HTTPS=$(get HTTPS_PORT); HTTP=${HTTP:-80}; HTTPS=${HTTPS:-443}
KEY=/etc/strongbox/master.key
CURL=(curl -s --noproxy '*' -m 10 --resolve "$HOST:$HTTPS:127.0.0.1" --resolve "$HOST:$HTTP:127.0.0.1")

[ -s "$KEY" ] && say "master key exists" ok || say "master key exists" no "$KEY"
[ "$(stat -c '%a %u' "$KEY" 2>/dev/null)" = "400 10001" ] && say "only Strongbox and root can read the master key" ok || say "only Strongbox and root can read the master key" no "$(stat -c 'mode %a, owner %u' "$KEY" 2>/dev/null)"
[ "$(stat -c %a .env 2>/dev/null)" = 600 ] && say "only root can read .env" ok || say "only root can read .env" no
for S in $(docker compose ps --services 2>/dev/null); do
  H=$(docker compose ps --format '{{.Health}}' "$S" 2>/dev/null)
  [ "$H" = healthy ] && say "container $S is healthy" ok || say "container $S is healthy" no "${H:-not running}"
done
R=$("${CURL[@]}" -k "https://$HOST:$HTTPS/health"); [[ "$R" == *'"ok"'* ]] && say "HTTPS answers, and the database works ($R)" ok || say "HTTPS answers, and the database works" no "$R"
R=$("${CURL[@]}" -o /dev/null -w '%{http_code} %{redirect_url}' "http://$HOST:$HTTP/"); [[ "$R" == "308 https://"* ]] && say "HTTP is sent to HTTPS" ok || say "HTTP is sent to HTTPS" no "$R (normal if you chose HTTP in General settings)"
R=$("${CURL[@]}" -k -o /dev/null -w '%{http_code}' "https://$HOST:$HTTPS/api/state"); [ "$R" = 401 ] && say "nothing is shown without signing in" ok || say "nothing is shown without signing in" no "$R"
R=$(echo | openssl s_client -connect "127.0.0.1:$HTTPS" -servername "$HOST" 2>/dev/null | openssl x509 -noout -enddate -checkend 1209600 2>/dev/null); [[ "$R" == *"will not expire"* ]] && say "the certificate is valid for more than 14 days" ok || say "the certificate is valid for more than 14 days" no "$R"
R=$(docker compose port db 5432 2>/dev/null); [ -z "$R" ] || [ "$R" = ":0" ] && say "the database is not reachable from the network" ok || say "the database is not reachable from the network" no "$R"
R=$(docker compose exec -T app id -u 2>/dev/null); [ "$R" = 10001 ] && say "Strongbox does not run as root" ok || say "Strongbox does not run as root" no "user ${R:-unknown}"
if command -v getenforce >/dev/null; then
  R=$(getenforce 2>/dev/null); [ "$R" = Enforcing ] && say "SELinux is on" ok || say "SELinux is on" no "$R"
  R=$(docker compose exec -T app cat /proc/1/attr/current 2>/dev/null | tr -d '\0'); [[ "$R" == *:container_t:* ]] && say "SELinux protects Strongbox" ok || say "SELinux protects Strongbox" no "${R:-unknown}. See step 1.2 of DEPLOYMENT.md"
fi
[ "$BAD" = 0 ] && echo "Everything is fine." || echo "Look at the problems above, then at: sudo docker compose logs --tail 50 app"
exit "$BAD"
