#!/usr/bin/env bash
# Allow one version of the program nkp on this server (2.7b), once for each version, before the first cluster of NKP is made from here.
#   sudo bash scripts/nkp-allow.sh VERSION SHA256_OF_NKP SHA256_OF_KUBECTL SHA256_OF_THE_BOOTSTRAP_IMAGE
#   sudo bash scripts/nkp-allow.sh list | remove VERSION
# The page New cluster gives the whole line, ready to paste. Why: to make a first cluster, nkp works with the Docker of this server, so it is as strong as
# root. The files come from the Software library, which IT Factory writes: only root says here which ones the updater may run (as with the update signers).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run it with sudo." >&2; exit 1; }
F=/etc/it-factory/nkp-allowed
install -d -m 700 /etc/it-factory
touch "$F"; chown root:root "$F"; chmod 644 "$F"
case "${1:-}" in
  list) cat "$F"; exit 0 ;;
  remove) sed -i "/^${2//[^0-9.]/} /d" "$F"; echo "NKP ${2:-} is not allowed on this server any more."; exit 0 ;;
esac
[[ "${1:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Give the version, such as 2.19.0, then the three SHA-256." >&2; exit 1; }
for x in "${2:-}" "${3:-}" "${4:-}"; do [[ "$x" =~ ^[0-9a-f]{64}$ ]] || { echo "A SHA-256 has 64 characters, 0 to 9 and a to f." >&2; exit 1; }; done
sed -i "/^${1//./\\.} /d" "$F"
echo "$1 $2 $3 $4" >> "$F"
[ -x /usr/local/sbin/it-factory-updater ] && /usr/bin/python3 /usr/local/sbin/it-factory-updater --hello || true   # the page sees it at once
echo "NKP $1 is allowed on this server. In IT Factory: Kubernetes, New cluster, Check again."
