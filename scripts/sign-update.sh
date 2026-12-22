#!/usr/bin/env bash
# On your PC, in your it-factory folder (Git Bash on Windows): sign a version and make the file to upload in Maintenance, Updates.
#   bash scripts/sign-update.sh /c/Users/jerem/Downloads/it-factory-2.5c.update
#                                             -> 2.5a: takes the version out of the .update file, signs it, and writes
#                                                it-factory-2.5c-signed.bundle beside it. Your files are not touched
#   bash scripts/sign-update.sh 2.5a          -> the same for a version your folder has already, in your Downloads folder
#   bash scripts/sign-update.sh 2.5a --from 2.4e -> a smaller file, for a server on 2.4e or any version after it
#   bash scripts/sign-update.sh --new-key     -> creates your signing key, once
#   bash scripts/sign-update.sh --server-line -> prints the command that lets the server trust your key
# Without --from, the file works on a server on 2.2 or on any version after it (2.5a).
# The key stays on your PC. Keep a copy of it in a safe place: without it, nobody can sign updates for your server.
set -euo pipefail
HERE=$PWD
cd "$(dirname "$0")/.."
KEY=${ITFACTORY_SIGNING_KEY:-$HOME/.ssh/it-factory-release}
WHO=${ITFACTORY_SIGNER:-$(git config user.email 2>/dev/null || echo "$USER@$(hostname)")}
OUT=${ITFACTORY_OUT:-}
OLDEST=2.2 # the oldest version that updates in one step: the file continues from it
no() { echo "$* Nothing was signed." >&2; exit 1; }
tag() { git rev-parse -q --verify "refs/tags/$1" 2>/dev/null; }
case "${1:-}" in
  --new-key)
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
  ""|-*) echo "Give the .update file I sent you, or a version: bash scripts/sign-update.sh /c/Users/jerem/Downloads/it-factory-2.5c.update" >&2; exit 1 ;;
esac
[ -f "$KEY" ] || { echo "No signing key yet. Run: bash scripts/sign-update.sh --new-key" >&2; exit 1; }

VER=$1
FILE=""
case "$1" in
  *.update | *.bundle | */*)
    FILE=$1
    [ -f "$FILE" ] || FILE="$HERE/$1" # a name given from the folder you were in
    [ -f "$FILE" ] || no "There is no file $1."
    VER=$(git bundle list-heads "$FILE" 2>/dev/null | sed -n 's#^[0-9a-f]* refs/tags/v\([0-9][0-9A-Za-z.]*\)$#\1#p') || VER=""
    [ -n "$VER" ] && [ "$(printf '%s\n' "$VER" | wc -l)" -eq 1 ] || no "$1 is not the .update file of one version."
    git bundle verify "$FILE" >/dev/null 2>&1 || no "$1 is damaged, or it continues from a version your folder does not have: download it again, or pull from GitHub first."
    NEW=$(git bundle list-heads "$FILE" "refs/tags/v$VER" | cut -d' ' -f1)
    OLD=$(tag "v$VER") || OLD=""
    [ -z "$OLD" ] || [ "$OLD" = "$NEW" ] || no "Your folder has another version $VER than this file, and a version is never written twice."
    [ -n "$OLD" ] || git fetch -q --no-tags "$FILE" "refs/tags/v$VER:refs/tags/v$VER" || no "$1 is damaged: download it again."
    [ -n "$OUT" ] || OUT=$(cd "$(dirname "$FILE")" && pwd) ;;
esac
[ -n "$OUT" ] || OUT=$HOME/Downloads
tag "v$VER" >/dev/null || { echo "Your folder has no version $VER. Give the file: bash scripts/sign-update.sh /c/Users/jerem/Downloads/it-factory-$VER.update" >&2; exit 1; }

PREV=""
case "${2:-}" in
  "") ;;
  --from)
    [ -n "${3:-}" ] || { echo "Give the version the server has now, such as: bash scripts/sign-update.sh $VER --from 1.8a" >&2; exit 1; }
    PREV="v${3#v}"
    tag "$PREV" >/dev/null || { echo "Your folder has no version ${PREV#v}." >&2; exit 1; }
    if [ "$(git rev-parse "$PREV^{commit}")" = "$(git rev-parse "v$VER^{commit}")" ] || ! git merge-base --is-ancestor "$PREV" "v$VER"; then
      no "Version ${PREV#v} does not come before $VER."
    fi ;;
  *) echo "Unknown option: $2. For a smaller file: bash scripts/sign-update.sh $VER --from 2.4e" >&2; exit 1 ;;
esac
if [ -z "$PREV" ] && tag "v$OLDEST" >/dev/null && [ "$(git rev-parse "v$OLDEST^{commit}")" != "$(git rev-parse "v$VER^{commit}")" ] && git merge-base --is-ancestor "v$OLDEST" "v$VER"; then
  PREV="v$OLDEST"
fi
[ -n "$PREV" ] || PREV=$(git describe --tags --abbrev=0 --match 'v[0-9]*' "v$VER^" 2>/dev/null) || no "No version before $VER in your folder."
INSIDE=$(git show "v$VER:itfactory/__init__.py" | sed -n 's/^__version__ = "\(.*\)"/\1/p')
[ "$INSIDE" = "$VER" ] || no "The code of v$VER says version $INSIDE."
git -c gpg.format=ssh -c gpg.ssh.program=ssh-keygen -c user.signingkey="$KEY.pub" tag -f -s "release-$VER" -m "IT Factory $VER" "v$VER^{commit}"
mkdir -p "$OUT"
git bundle create "$OUT/it-factory-$VER-signed.bundle" "release-$VER" "^$PREV"
echo
echo "Signed: $OUT/it-factory-$VER-signed.bundle (for a server on ${PREV#v}, or on any version after it)."
echo "$(wc -c < "$OUT/it-factory-$VER-signed.bundle" | tr -d ' ') bytes, SHA-256 $(sha256sum "$OUT/it-factory-$VER-signed.bundle" | cut -d' ' -f1)"
LAST=$(git describe --tags --abbrev=0 --match 'v[0-9]*' "v$VER^" 2>/dev/null) || LAST=""
[ -z "$LAST" ] || [ "$LAST" = "$PREV" ] || echo "A much smaller file, for servers on ${LAST#v} only: bash scripts/sign-update.sh $VER --from ${LAST#v}"
echo "1. Upload it in Maintenance, Updates."
echo "2. Keep GitHub, then your folder, in step:"
echo "  git push origin 'v$VER^{commit}:refs/heads/main' v$VER release-$VER"
echo "  git checkout main && git merge --ff-only v$VER"
