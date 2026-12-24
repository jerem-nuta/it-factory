#!/usr/bin/env bash
# =====================================================================================================================
# @TITLE@
# One VM, from an empty @OS@ to the image that NDB takes for a @PROFILE@ software profile.
# Made by IT Factory @VERSION@.
#
# On the VM:
#   sudo bash @FILE@ check         reads the VM and says what it would do; changes nothing
#   sudo bash @FILE@ all           every step in order; asks before it formats a disk
#   sudo bash @FILE@ from STEP     goes on from a step, after a failure
#   sudo bash @FILE@ only STEP     one step
#   sudo bash @FILE@ validate      the final tests; run them again after the restart
#   sudo bash @FILE@ steps         the list of the steps
#
# Settings, before the command, for example:  sudo LAYOUT=software bash @FILE@ all
#   LAYOUT   auto (default): found from the empty disks; none: no other disk; software: one disk for the software;
#            4+2: one for the software, 4 striped for the data, 2 striped for the logs
#   SOFTWARE_DISK, DATA_DISKS, LOG_DISKS   to name the disks yourself: SOFTWARE_DISK=sdb DATA_DISKS="sdc sdd sde sdf" LOG_DISKS="sdg sdh"
#   PROXY    http://proxy:port when the VM reaches the Internet through a proxy
#   SOURCES_URL   a pack of the sources made by this script (sources.tar.gz), when the VM does not reach the Internet
#   JOBS     compilers at the same time (default: the number of vCPU, and 2 GB of memory for each)
#   FOR      image (default): every service stopped, for NDB; server: a first database, started, to use now
#   NDB_USER the user NDB signs in with (default: ndb), made with sudo without a password; none: you have yours
#
# Every step ends with its own check. Nothing goes on after a failed one. The log: /var/log/@SET@-build.log
# =====================================================================================================================
set -Eeuo pipefail

SET=@SET@; SYSTEM=@SYSTEM@      # what this script is for
MEMORY=$(awk '/MemTotal/{print int($2/1024/1024+0.5)}' /proc/meminfo); [ "$MEMORY" -ge 1 ] || MEMORY=1
LAYOUT="${LAYOUT:-auto}"; PROXY="${PROXY:-}"; JOBS="${JOBS:-$(( MEMORY/2 < 1 ? 1 : MEMORY/2 < $(nproc) ? MEMORY/2 : $(nproc) ))}"
SOFTWARE_DISK="${SOFTWARE_DISK:-}"; DATA_DISKS="${DATA_DISKS:-}"; LOG_DISKS="${LOG_DISKS:-}"; CONFIRM="${CONFIRM:-}"; SOURCES_URL="${SOURCES_URL:-}"; FOR="${FOR:-image}"; PACK="${PACK:-}"; NDB_USER="${NDB_USER:-ndb}"
[ -z "$PROXY" ] || export http_proxy="$PROXY" https_proxy="$PROXY"
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive

SRC=/opt/src                    # the sources, removed at the end
SOFT=@HOME@                     # @ENGINE@, on the software disk: the software home to give NDB
DATA=@DATA@; LOGS=@LOGS@        # the disks for the data and the logs, if there are any
LOG=/var/log/$SET-build.log
STATE=/var/lib/$SET-build       # one small file for each step done
TRY=/var/tmp/$SET-try           # the test databases, removed at the end
@PART settings@
FAILS=0
@SHARED helpers@
asdb(){ runuser -u $DBUSER -- env PATH="$SOFT/bin:/usr/local/bin:/usr/bin:/bin" LC_ALL=C.UTF-8 "$@"; }
data_at(){ mountpoint -q $DATA && echo $DATA/$SET || echo /var/lib/$SET; }                      # where a first database goes
open_port(){ ! { command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; } || { local p; for p in "$@"; do firewall-cmd -q --permanent --add-port="$p/tcp"; done; firewall-cmd -q --reload; }; }

# ------------------------------------------------------------------------------------------------------------ the disks
@SHARED disks@
#@ disks | The disks | Each disk is empty before it is used. The software has its own disk, because an NDB software profile keeps the system and the database software apart. Data and logs, if any, are striped: 4 disks and 2 disks.
do_disks(){
  disks_plan
  if [ "$LAYOUT" = none ]; then warn "no other disk: the software goes on the system disk. NDB wants a disk of its own for it"; mkdir -p $SOFT; return 0; fi
  say "  Will be formatted: $SOFTWARE_DISK (software) ${DATA_DISKS:+| $DATA_DISKS (data)} ${LOG_DISKS:+| $LOG_DISKS (logs)}"
  [ "$CONFIRM" = FORMAT ] || read -rp "  Type FORMAT to go on: " CONFIRM
  [ "$CONFIRM" = FORMAT ] || { ko "nothing was changed"; return 1; }
  if [ "$SYSTEM" = ubuntu ]; then apt-get install -y -qq lvm2 xfsprogs; else dnf install -y -q lvm2 xfsprogs; fi
  # shellcheck disable=SC2086
  { disk_make soft $SOFT $SOFTWARE_DISK
    [ -z "$DATA_DISKS" ] || disk_make data $DATA $DATA_DISKS
    [ -z "$LOG_DISKS" ] || disk_make log $LOGS $LOG_DISKS; }
}
ok_disks(){
  [ -d $SOFT ] || ko "$SOFT is missing"
  if grep -q " $SOFT " /etc/fstab; then findmnt -no SOURCE,FSTYPE,SIZE $SOFT; lvs --noheadings -o lv_name,stripes,lv_size; mountpoint -q $SOFT && ok "$SOFT is on its own disk"; else ok "$SOFT is on the system disk"; fi
}

@PART packages@
#@ sources | The sources | @SOURCES_WHY@ The commit or the SHA-256 is compared: one that differs stops everything. A folder already in /opt/src at the right commit is kept, so the VM can work without the Internet.
do_sources(){
  mkdir -p $SRC
  if [ -n "$SOURCES_URL" ]; then curl -fsSL "$SOURCES_URL" | tar -xz -C $SRC && ok "the pack of the sources"; fi
  local name url tag commit sub sha
  while read -r name url tag commit sub; do      # Git: the tag, its commit, and the parts of it that are needed
    [ -n "$name" ] || continue
    [ "$(git -c safe.directory='*' -C $SRC/$name rev-parse HEAD 2>/dev/null)" = "$commit" ] || { rm -rf "${SRC:?}/$name"; git -c advice.detachedHead=false clone -q --depth 1 -b "$tag" "$url" $SRC/$name; }
    git -c safe.directory='*' -C $SRC/$name reset -q --hard      # every file as this commit has it, also from a pack or an earlier try
    [ -z "$sub" ] || [ -n "$(ls -A "$SRC/$name/$sub" 2>/dev/null)" ] || git -c safe.directory='*' -C $SRC/$name submodule --quiet update --init --depth 1 "$sub"
    [ "$(git -c safe.directory='*' -C $SRC/$name rev-parse HEAD)" = "$commit" ] && ok "$name $tag, commit ${commit:0:12}" || ko "$name $tag is not the commit $commit"
  done <<< "$SOURCES"
  while read -r name url sha; do                 # a file: its SHA-256
    [ -n "$name" ] || continue
    echo "$sha  $SRC/$name" | sha256sum --quiet -c - >/dev/null 2>&1 || curl -fsSL -o "$SRC/$name" "$url"
    echo "$sha  $SRC/$name" | sha256sum --quiet -c - && ok "$name, SHA-256" || ko "$name is not the file that was tested"
  done <<< "$FILES"
  [ -z "$PACK" ] || pack "$PACK"
}
ok_sources(){ ok "$(du -sh $SRC | cut -f1) in $SRC"; }
@SHARED pack@

@PART steps@
@SHARED settings@
@SHARED ndb@
@PART test@
#@ off | All services off | @ENGINE@ is installed, stopped, and does not start with the VM. NDB starts it itself: a copy that boots with a database already on its port cannot be used.
do_off(){
  local u; test_off; rm -rf $TRY
  for u in $UNITS; do if systemctl cat "$u" >/dev/null 2>&1; then ! systemd || systemctl stop "$u"; systemctl --root=/ disable "$u" 2>/dev/null || true; fi; done
  rm -f $STATE/server
}
ok_off(){ services_are_off; }
services_are_off(){
  local p u
  for p in $PORTS; do free "$p" || ko "something listens on $p"; done
  for u in $UNITS; do [[ "$(systemctl --root=/ is-enabled "$u" 2>/dev/null || true)" != enabled ]] || ko "$u starts with the VM"; done
  [ $FAILS != 0 ] || ok "nothing listens on ${PORTS// /, }, and nothing of @ENGINE@ starts with the VM"
}

@PART server@
ok_server(){
  [ "$(systemctl is-enabled "$UNIT")" = enabled ] && [ "$(systemctl is-active "$UNIT")" = active ] && ok "@ENGINE@ runs, and starts with the VM" || ko "@ENGINE@ does not run, or does not start with the VM"
  is "it answers" "$DB" "$(server_says)"; ok "its data: $(data_at)"
}

#@ clean | Clean | The sources and the tests are removed. What stays: the programs, the log, and @HOME@/BUILD.txt, which says what was built and from which commits.
do_clean(){
  { echo "$SET, built on $(date '+%Y-%m-%d %H:%M') on $(. /etc/os-release; echo "$PRETTY_NAME")"; echo "$SOURCES"; echo "$FILES"; } | grep . > $SOFT/BUILD.txt
  cd /; rm -rf $SRC $TRY; if [ "$SYSTEM" = ubuntu ]; then apt-get clean; else dnf clean all -q; fi
  chown -R $DBUSER: $SOFT                 # NDB: the software belongs to the user who runs the database
}
ok_owner(){ [ "$(stat -c %U $SOFT/bin)" = "$DBUSER" ] && ok "$SOFT belongs to $DBUSER, as NDB asks" || ko "$SOFT does not belong to $DBUSER: sudo chown -R $DBUSER: $SOFT"; }
ok_clean(){ if [ -e $SRC ]; then ko "the sources are still in $SRC: the step clean did not run"; elif [ -s $SOFT/BUILD.txt ]; then ok "the sources are gone; $SOFT/BUILD.txt says what was built"; else ko "$SOFT/BUILD.txt is missing"; fi; }

# ------------------------------------------------------------------------------------------------------ the checks before
check(){
  say "== The VM"; local bad=0 f p
  . /etc/os-release; [[ "$ID $VERSION_ID" == @OS_MATCH@ ]] && ok "$PRETTY_NAME" || { ko "this script is for @OS@, not $PRETTY_NAME" || bad=1; }
  [ "$(uname -m)" = x86_64 ] && ok "x86_64" || { ko "this script is for x86_64" || bad=1; }
  [ "$MEMORY" -ge "$NEED_GB" ] && ok "$(nproc) vCPU, $MEMORY GB of memory" || { ko "$MEMORY GB of memory: $NEED_GB GB at least" || bad=1; }
  f=$(df -BG --output=avail / | tail -1 | tr -dc 0-9); [ "$f" -ge "$NEED_DISK" ] && ok "$f GB free on /" || { ko "$f GB free on /: $NEED_DISK GB at least" || bad=1; }
  for p in $PORTS; do free "$p" || { ko "something listens on $p: a database already runs here" || bad=1; }; done
  cpu_ok || bad=1
  if [ -n "$SOURCES_URL" ]; then curl -fsSL -r 0-0 -o /dev/null --max-time 15 "$SOURCES_URL" && ok "reaches the pack of the sources" || { ko "does not reach the pack of the sources" || bad=1; }
  else for f in $SITES; do curl -fsSL -r 0-0 -o /dev/null --max-time 15 "$f" 2>/dev/null && ok "reaches $(cut -d/ -f1-3 <<< "$f")" || warn "does not reach $(cut -d/ -f1-3 <<< "$f"): set PROXY, or put the sources in $SRC first"; done; fi
  say "== The disks"; lsblk -do NAME,SIZE,TYPE,MOUNTPOINTS | grep -v loop || true
  if disks_plan; then case "$LAYOUT" in none) warn "no empty disk: the software would go on the system disk";; *) ok "software: $SOFTWARE_DISK"; [ -z "$DATA_DISKS" ] || ok "data, striped: $DATA_DISKS"; [ -z "$LOG_DISKS" ] || ok "logs, striped: $LOG_DISKS";; esac; else bad=1; fi
  [ $bad = 0 ] && say "Ready. Nothing was changed." || { say "Not ready. Nothing was changed."; return 1; }
}
@SHARED look@
# ------------------------------------------------------------------------------------------------------- the final tests
validate(){ # every test is done, also after one that is KO
  local n=0 bad=0 s; say "== The final tests of $SET, $(date '+%Y-%m-%d %H:%M'), $(uptime -p 2>/dev/null || true)"
  group(){ FAILS=0; "$@" || FAILS=$((FAILS+1)); n=$((n+1)); [ $FAILS = 0 ] || bad=$((bad+1)); }
  for s in $(steps); do case $s in sources|packages|test|test-ha|clean|off|ndb) ;; *) group "ok_$s";; esac; done
  [ "$FOR" = server ] || group services_are_off
  group ok_clean; group ok_owner
  libraries(){ [ -z "$(ldd "$1" | grep "not found")" ] && ok "$1 finds its libraries" || ko "$1 misses a library"; }
  for s in $PROGRAMS; do group libraries "$s"; done
  [ "$FOR" = server ] || { say "== Is it ready for NDB?"; group ok_ndb; }
  [ $bad = 0 ] && say "ALL GOOD: $n groups of tests" || { say "$bad of $n groups of tests are KO"; return 1; }
}
# ------------------------------------------------------ a database to register the VM in NDB, if NDB asks for one that runs
@PART register@
steps(){ local n=ndb; [ "$FOR" != server ] || n=""; echo disks packages sources $STEPS settings $n $TESTS "$([ "$FOR" = server ] && echo server || echo off)" clean; }
@SHARED run@
