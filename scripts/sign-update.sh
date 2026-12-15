#!/usr/bin/env bash
# On your PC, in your it-factory folder (Git Bash on Windows): sign a version and make the file to upload in Administration, Updates.
#   bash scripts/sign-update.sh 1.0g          -> it-factory-1.0g-signed.bundle, in your Downloads folder
#   bash scripts/sign-update.sh 2.0a --from 1.8a -> one file for a server on 1.8a or any version after it (several versions at once)
#   bash scripts/sign-update.sh --new-key     -> creates your signing key, once
#   bash scripts/sign-update.sh --server-line -> prints the command that lets the server trust your key
# The key stays on your PC. Keep a copy of it in a safe place: without it, nobody can sign updates for your server.
set -euo pipefail
cd "$(dirname "$0")/.."
KEY=${ITFACTORY_SIGNING_KEY:-$HOME/.ssh/it-factory-release}
# The key made for Adminbox (2.1 and older) is still yours: used when there is no it-factory-release yet.
[ -z "${ITFACTORY_SIGNING_KEY:-}" ] && [ ! -f "$KEY" ] && [ -f "$HOME/.ssh/adminbox-release" ] && KEY=$HOME/.ssh/adminbox-release
WHO=${ITFACTORY_SIGNER:-$(git config user.email 2>/dev/null || echo "$USER@$(hostname)")}
OUT=${ITFACTORY_OUT:-$HOME/Downloads}
case "${1:-}" in
  --new-key)  # always an it-factory-release key: an old adminbox-release beside it is not reused
    KEY=${ITFACTORY_SIGNING_KEY:-$HOME/.ssh/it-factory-release}
    [ -f "$KEY" ] && { echo "You already have a signing key: $KEY"; exit 0; }
    mkdir -p "$(dirname "$KEY")"
    ssh-keygen -t ed25519 -C "$WHO it-factory updates" -f "$KEY"
    echo "Created $KEY. Now run: bash scripts/sign-update.sh --server-line"
    exit 0 ;;
  --server-line)
    [ -f "$KEY.pub" ] || { echo "No signing key yet. Run: bash scripts/sign-update.sh --new-key" >&2; exit 1; }
    echo "Paste this line on the server:"
    echo
    echo "echo '$WHO namespaces=\"git\" $(cut -d' ' -f1,2 "$KEY.pub")' | sudo tee /etc/it-factory/update-signers"
    exit 0 ;;
  ""|-*) echo "Give the version to sign, such as: bash scripts/sign-update.sh 1.0g" >&2; exit 1 ;;
esac
VER=$1
[ -f "$KEY" ] || { echo "No signing key yet. Run: bash scripts/sign-update.sh --new-key" >&2; exit 1; }
git rev-parse -q --verify "refs/tags/v$VER" >/dev/null || { echo "Your folder has no version $VER. Pull its bundle first (DEPLOYMENT.md, Part 3)." >&2; exit 1; }
PREV=""
case "${2:-}" in
  "") ;;
  --from)
    [ -n "${3:-}" ] || { echo "Give the version the server has now, such as: bash scripts/sign-update.sh $VER --from 1.8a" >&2; exit 1; }
    PREV="v${3#v}"
    git rev-parse -q --verify "refs/tags/$PREV" >/dev/null || { echo "Your folder has no version ${PREV#v}." >&2; exit 1; }
    if [ "$(git rev-parse "$PREV^{commit}")" = "$(git rev-parse "v$VER^{commit}")" ] || ! git merge-base --is-ancestor "$PREV" "v$VER"; then
      echo "Version ${PREV#v} does not come before $VER. Nothing was signed." >&2; exit 1
    fi ;;
  *) echo "Unknown option: $2. To skip versions: bash scripts/sign-update.sh $VER --from 1.8a" >&2; exit 1 ;;
esac
[ -n "$PREV" ] || PREV=$(git describe --tags --abbrev=0 --match 'v[0-9]*' "v$VER^" 2>/dev/null) || { echo "No version before $VER in your folder." >&2; exit 1; }
INSIDE=$(git show "v$VER:itfactory/__init__.py" | sed -n 's/^__version__ = "\(.*\)"/\1/p')
[ "$INSIDE" = "$VER" ] || { echo "The code of v$VER says version $INSIDE. Nothing was signed." >&2; exit 1; }
git -c gpg.format=ssh -c gpg.ssh.program=ssh-keygen -c user.signingkey="$KEY.pub" tag -f -s "release-$VER" -m "IT Factory $VER" "v$VER^{commit}"
mkdir -p "$OUT"
git bundle create "$OUT/it-factory-$VER-signed.bundle" "release-$VER" "^$PREV"
echo
echo "Signed: $OUT/it-factory-$VER-signed.bundle (for a server on ${PREV#v}, or on any version after it)."
echo "Upload it in Administration, Updates. Keep GitLab in step too:"
echo "  git push origin main v$VER release-$VER"
