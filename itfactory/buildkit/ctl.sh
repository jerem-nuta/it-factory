#!/usr/bin/env bash
# The hand of IT Factory on this VM, for one build. Only root may change it. The key of the build may run it with sudo, and nothing else
# (/etc/sudoers.d/it-factory-build). "end" removes the key, that rule and this folder.
set -euo pipefail
H=/var/lib/it-factory-build; UNIT=it-factory-build
[ "$(id -u)" = 0 ] || { echo "root only"; exit 1; }
boot(){ echo "$(cat /proc/sys/kernel/random/boot_id)-$(awk '{print $22}' /proc/1/stat)"; }   # changes at each start of the VM
name(){ case "$1" in run.out|after.out|build.sh|sources.tar.gz) ;; *) echo "not a file of the build"; exit 1;; esac; }
case "${1:-}" in
  first) # USER KEYFILE   the key, the sudo rule
    U="$2"; HOME_OF=$(getent passwd "$U" | cut -d: -f6); G=$(id -gn "$U")
    install -d -o "$U" -g "$G" -m 700 "$HOME_OF/.ssh"; K="$HOME_OF/.ssh/authorized_keys"; [ -f "$K" ] || install -o "$U" -g "$G" -m 600 /dev/null "$K"
    [ ! -s "$K" ] || [ -z "$(tail -c1 "$K")" ] || echo >> "$K"
    echo "restrict $(cat "$H/key.pub")" >> "$K"; ! command -v restorecon >/dev/null || restorecon -R "$HOME_OF/.ssh"
    echo "$K" > "$H/keys"
    if [ "$U" != root ]; then echo "$U ALL=(root) NOPASSWD: $H/ctl.sh" > /etc/sudoers.d/it-factory-build.new; chmod 440 /etc/sudoers.d/it-factory-build.new
      visudo -cqf /etc/sudoers.d/it-factory-build.new; mv /etc/sudoers.d/it-factory-build.new /etc/sudoers.d/it-factory-build; fi
    echo ready;;
  run) # OUT ARGUMENTS   build.sh with these arguments, as a unit of systemd: it goes on when nobody is connected
    OUT="$2"; name "$OUT"; shift 2
    ! systemctl -q is-active $UNIT || { echo "already running"; exit 1; }
    rm -f "$H/code"
    systemd-run -q --collect --unit=$UNIT bash -c "set -a; . $H/settings; set +a; bash $H/build.sh \"\$@\" >> $H/$OUT 2>&1 < /dev/null; echo \$? > $H/code" run "$@"
    echo started;;
  status) # FROM   where it is: the steps done, what it said after FROM bytes, the end of the log of the step
    SET=$(sed -n 's/^SET=//p' "$H/settings"); L=/var/log/$SET-build.log
    echo "boot|$(boot)"; echo "unit|$(systemctl is-active $UNIT 2>/dev/null || true)"; echo "code|$(cat "$H/code" 2>/dev/null || true)"
    for f in /var/lib/"$SET"-build/*; do [ ! -f "$f" ] || echo "done|$(basename "$f")|$(cat "$f")"; done
    echo "size|$(stat -c %s "$H/run.out" 2>/dev/null || echo 0)"
    # shellcheck disable=SC2012
    S=$(ls -t "$L".* 2>/dev/null | head -1 || true); [ -z "$S" ] || { echo "log|${S##*.}"; tail -c 1500 "$S" | tail -6 | tr -d '\r' | cut -c1-200 | sed 's/^/tail|/'; }
    echo ---; [ ! -f "$H/run.out" ] || tail -c +"$(( ${2:-0} + 1 ))" "$H/run.out" | head -c 200000;;
  put) name "$2"; umask 077; cat > "$H/$2.new"; echo "$3  $H/$2.new" | sha256sum --quiet -c -; mv "$H/$2.new" "$H/$2"; echo kept;;
  get) name "$2"; cat "$H/$2";;
  log) SET=$(sed -n 's/^SET=//p' "$H/settings"); [[ "$2" =~ ^[a-z-]+$ ]]; tail -c 400000 "/var/log/$SET-build.log.$2";;
  pack) stat -c %s "$H/sources.tar.gz"; sha256sum "$H/sources.tar.gz" | cut -d' ' -f1;;
  forget) # SET   what an earlier build noted, before a new start from the first step
    [[ "$2" =~ ^[a-z0-9-]+$ ]]; rm -rf "/var/lib/$2-build" "$H/run.out" "$H/after.out"; rm -f "/var/log/$2-build.log"*; echo forgotten;;
  stop) systemctl stop $UNIT 2>/dev/null || true; echo stopped;;
  reboot) systemd-run -q --collect --on-active=2 systemctl reboot; echo "it restarts";;
  end) K=$(cat "$H/keys"); P=$(cut -d' ' -f2 "$H/key.pub"); T=$(mktemp); grep -vF "$P" "$K" > "$T" || true; cat "$T" > "$K"; rm -f "$T"
    rm -f /etc/sudoers.d/it-factory-build; echo clean; rm -rf /var/lib/it-factory-build;;
  *) echo "first run status put get log pack forget stop reboot end"; exit 1;;
esac
