#!/usr/bin/env bash
# On your PC, in your adminbox folder (Git Bash on Windows): sign a version and make the file to upload in Administration, Updates.
#   bash scripts/sign-update.sh 1.0g          -> adminbox-1.0g-signed.bundle, in your Downloads folder
#   bash scripts/sign-update.sh --new-key     -> creates your signing key, once
#   bash scripts/sign-update.sh --server-line -> prints the command that lets the server trust your key
# The key stays on your PC. Keep a copy of it in a safe place: without it, nobody can sign updates for your server.
set -euo pipefail
cd "$(dirname "$0")/.."
KEY=${ADMINBOX_SIGNING_KEY:-$HOME/.ssh/adminbox-release}
WHO=${ADMINBOX_SIGNER:-$(git config user.email 2>/dev/null || echo "$USER@$(hostname)")}
OUT=${ADMINBOX_OUT:-$HOME/Downloads}
case "${1:-}" in
  --new-key)
    [ -f "$KEY" ] && { echo "You already have a signing key: $KEY"; exit 0; }
    mkdir -p "$(dirname "$KEY")"
    ssh-keygen -t ed25519 -C "$WHO adminbox updates" -f "$KEY"
    echo "Created $KEY. Now run: bash scripts/sign-update.sh --server-line"
    exit 0 ;;
  --server-line)
    [ -f "$KEY.pub" ] || { echo "No signing key yet. Run: bash scripts/sign-update.sh --new-key" >&2; exit 1; }
    echo "Paste this line on the server:"
    echo
    echo "echo '$WHO namespaces=\"git\" $(cut -d' ' -f1,2 "$KEY.pub")' | sudo tee /etc/adminbox/update-signers"
    exit 0 ;;
  ""|-*) echo "Give the version to sign, such as: bash scripts/sign-update.sh 1.0g" >&2; exit 1 ;;
esac
VER=$1
[ -f "$KEY" ] || { echo "No signing key yet. Run: bash scripts/sign-update.sh --new-key" >&2; exit 1; }
git rev-parse -q --verify "refs/tags/v$VER" >/dev/null || { echo "Your folder has no version $VER. Pull its bundle first (DEPLOYMENT.md, Part 3)." >&2; exit 1; }
PREV=$(git describe --tags --abbrev=0 --match 'v[0-9]*' "v$VER^" 2>/dev/null) || { echo "No version before $VER in your folder." >&2; exit 1; }
INSIDE=$(git show "v$VER:adminbox/__init__.py" | sed -n 's/^__version__ = "\(.*\)"/\1/p')
[ "$INSIDE" = "$VER" ] || { echo "The code of v$VER says version $INSIDE. Nothing was signed." >&2; exit 1; }
git -c gpg.format=ssh -c gpg.ssh.program=ssh-keygen -c user.signingkey="$KEY.pub" tag -f -s "release-$VER" -m "Adminbox $VER" "v$VER^{commit}"
mkdir -p "$OUT"
git bundle create "$OUT/adminbox-$VER-signed.bundle" "release-$VER" "^$PREV"
echo
echo "Signed: $OUT/adminbox-$VER-signed.bundle (continues from ${PREV#v})."
echo "Upload it in Administration, Updates. Keep GitLab in step too:"
echo "  git push origin main v$VER release-$VER"
