#!/usr/bin/env bash
# Rocky Linux 10 settings for an IT Factory server (2.2): CPU, memory, disks, network queues, Docker, PostgreSQL.
# Sized for up to 5 Prism Centrals and 10,000 VMs, with Flow logs and ZTF on.
#
#   sudo bash scripts/tune-rocky.sh check   what this server has, and what would change (changes nothing)
#   sudo bash scripts/tune-rocky.sh apply   make the changes; each file it replaces is kept in /etc/it-factory/tuning-backup
#   sudo bash scripts/tune-rocky.sh db      the PostgreSQL memory settings, sized from this server's memory (then restart it)
#   sudo bash scripts/tune-rocky.sh undo    put every file back as it was before "apply", and the PostgreSQL settings
#
# Nothing restarts by itself: Docker and the database are restarted by you, when nobody works (the commands are printed).
set -euo pipefail
cd "$(dirname "$0")/.."
BACK=/etc/it-factory/tuning-backup
PROFILE=/etc/tuned/it-factory-vm/tuned.conf
NET=/etc/sysctl.d/90-it-factory-net.conf
UDEV=/etc/udev/rules.d/60-it-factory-disks.rules
JOURNAL=/etc/systemd/journald.conf.d/it-factory.conf
DAEMON=/etc/docker/daemon.json
WARN=0
say() { if [ "$2" = ok ]; then echo "OK      $1"; else echo "CHANGE  $1${3:+: $3}"; WARN=$((WARN + 1)); fi; }

check() {
  local cpus mem_gb flags disk_gb sys_gb root nic q
  cpus=$(nproc); mem_gb=$(awk '/MemTotal/ {printf "%d", $2 / 1048576 + 0.5}' /proc/meminfo)
  flags=$(grep -m1 '^flags' /proc/cpuinfo)
  echo "This server: $cpus vCPU, $mem_gb GB of memory, $(. /etc/os-release && echo "$PRETTY_NAME"), kernel $(uname -r)"
  # Rocky Linux 10 needs x86-64-v3 (AVX2 and others): on AHV, give the VM the host's CPU type, or a model with AVX2.
  [[ " $flags " == *" avx2 "* && " $flags " == *" bmi2 "* && " $flags " == *" fma "* ]] && say "CPU level x86-64-v3 (AVX2, BMI2, FMA)" ok || say "CPU level x86-64-v3" no "missing: Rocky Linux 10 needs it. On AHV: acli vm.update <name> cpu_passthrough=true (VM off)"
  [[ " $flags " == *" aes "* ]] && say "AES-NI, for the encryption of every secret and of HTTPS" ok || say "AES-NI" no "missing: give the VM the host's CPU type"
  [ "$cpus" -ge 4 ] && say "4 vCPU or more ($cpus)" ok || say "4 vCPU or more" no "$cpus: 4 for a lab, 8 with 10,000 VMs and Flow logs"
  [ "$mem_gb" -ge 15 ] && say "16 GB of memory ($mem_gb GB)" ok || say "16 GB of memory" no "$mem_gb GB: give it 16 GB"
  # Docker keeps everything in its root folder: /data/docker on the second disk (DEPLOYMENT.md, step 1.0).
  root=$(docker info --format '{{.DockerRootDir}}' 2>/dev/null) || root=""
  [ -n "$root" ] || root=$(sed -n 's/.*"data-root" *: *"\([^"]*\)".*/\1/p' "$DAEMON" 2>/dev/null | head -1) || true
  root=${root:-/var/lib/docker}
  [ -d "$root" ] && [ "$(findmnt -no SOURCE --target "$root" 2>/dev/null)" != "$(findmnt -no SOURCE --target / 2>/dev/null)" ] && say "Docker ($root) is on a disk of its own" ok || say "Docker ($root) is on a disk of its own" no "it is on the system disk: mount the second disk on /data, step 1.0"
  disk_gb=$(df -BG --output=avail "$root" 2>/dev/null | tail -1 | tr -dc 0-9) || true; disk_gb=${disk_gb:-0}
  [ "$disk_gb" -ge 40 ] && say "40 GB free or more for Docker and the database ($root: $disk_gb GB)" ok || say "40 GB free for $root" no "$disk_gb GB: a second disk of 100 GB, XFS, on /data"
  [ "$(findmnt -no FSTYPE --target "$root" 2>/dev/null)" = xfs ] && say "$root is on XFS" ok || say "$root is on XFS" no "$(findmnt -no FSTYPE --target "$root" 2>/dev/null)"
  if [[ "$root" == /data/* ]]; then
    grep -qw /data <<< "$(systemctl show docker -p RequiresMountsFor --value 2>/dev/null)" && say "Docker waits for /data (it never starts on an empty folder)" ok || say "Docker waits for /data" no "missing /etc/systemd/system/docker.service.d/it-factory-data.conf: step 1.0"
  fi
  sys_gb=$(df -BG --output=avail / 2>/dev/null | tail -1 | tr -dc 0-9) || true; sys_gb=${sys_gb:-0}
  [ "$sys_gb" -ge 5 ] && say "5 GB free or more on the system disk, for the backups and the logs (/: $sys_gb GB)" ok || say "5 GB free on the system disk" no "$sys_gb GB: copy the old backups off, then delete them"
  systemctl is-enabled fstrim.timer > /dev/null 2>&1 && say "fstrim each week: freed blocks go back to the Nutanix container" ok || say "fstrim.timer" no "off"
  [ "$(tuned-adm active 2>/dev/null | awk -F': ' '{print $2}')" = it-factory-vm ] && say "tuned profile it-factory-vm" ok || say "tuned profile it-factory-vm" no "$(tuned-adm active 2>/dev/null | awk -F': ' '{print $2}')"
  [ -f "$NET" ] && say "network settings ($NET)" ok || say "network settings" no "$NET is missing"
  nic=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p')
  if [ -n "$nic" ]; then
    q=$(ls -d /sys/class/net/"$nic"/queues/rx-* 2>/dev/null | wc -l)
    [ "$q" -ge 2 ] || [ "$cpus" -lt 4 ] && say "network card $nic: $q receive queues" ok || say "network card $nic: $q receive queue" no "on AHV, more queues spread the interrupts: acli vm.nic_update <name> <mac> queues=4 (VM off)"
  fi
  [ "$(cat /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null | grep -o '\[[a-z]*\]')" = "[madvise]" ] && say "transparent huge pages on request only (madvise)" ok || say "transparent huge pages" no "$(cat /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null)"
  [ "$(sysctl -n vm.swappiness)" -le 10 ] && say "swappiness 10 or less" ok || say "swappiness" no "$(sysctl -n vm.swappiness)"
  [ "$(sysctl -n net.core.rmem_max)" -ge 26214400 ] && say "UDP receive buffers 25 MB (syslog bursts)" ok || say "UDP receive buffers" no "$(sysctl -n net.core.rmem_max) bytes"
  [ "$(sysctl -n net.ipv4.tcp_congestion_control)" = bbr ] && say "TCP congestion control BBR" ok || say "TCP congestion control BBR" no "$(sysctl -n net.ipv4.tcp_congestion_control)"
  if [ -f "$DAEMON" ] && python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); sys.exit(not (d.get("live-restore") and d.get("userland-proxy") is False and d.get("log-opts", {}).get("max-size")))' "$DAEMON"; then
    say "Docker: live-restore, no userland proxy, logs rotated" ok
  else
    say "Docker: live-restore, no userland proxy, logs rotated" no "$DAEMON"
  fi
  chronyc tracking > /dev/null 2>&1 && [ "$(chronyc tracking | awk -F': ' '/Leap status/ {print $2}')" = Normal ] && say "time in sync (phone codes, Active Directory)" ok || say "time in sync" no "see: chronyc sources"
  [ "$(getenforce 2>/dev/null)" = Enforcing ] && say "SELinux enforcing" ok || say "SELinux enforcing" no "$(getenforce 2>/dev/null)"
  echo; [ "$WARN" = 0 ] && echo "Nothing to change." || echo "$WARN to look at. To make the changes this script makes: sudo bash scripts/tune-rocky.sh apply"
}

keep() {  # keep the file as it is now, once: "undo" puts it back (a file that did not exist is removed again)
  local f=$1 b; b="$BACK$f"
  [ -e "$b" ] || [ -e "$b.absent" ] && return 0
  mkdir -p "$(dirname "$b")"
  if [ -e "$f" ]; then cp -a "$f" "$b"; else touch "$b.absent"; fi
}

apply() {
  install -d -m 700 "$BACK"
  dnf -q -y install tuned chrony > /dev/null
  # 1. tuned: the virtual-guest profile, plus memory settings for a database server.
  keep "$PROFILE"
  mkdir -p "$(dirname "$PROFILE")"
  cat > "$PROFILE" <<'EOF'
# IT Factory (scripts/tune-rocky.sh): virtual-guest, plus memory for PostgreSQL and the containers.
[main]
summary=IT Factory on Nutanix AHV
include=virtual-guest

[vm]
transparent_hugepages=madvise

[sysctl]
vm.swappiness=10
vm.dirty_background_ratio=5
vm.dirty_ratio=10
vm.max_map_count=262144
EOF
  systemctl enable --now tuned > /dev/null 2>&1
  tuned-adm profile it-factory-vm
  # 2. Network: room for syslog bursts (UDP), longer queues, BBR with fq.
  keep "$NET"
  cat > "$NET" <<'EOF'
# IT Factory (scripts/tune-rocky.sh). Undo: sudo bash scripts/tune-rocky.sh undo
net.core.default_qdisc = fq
net.ipv4.tcp_congestion_control = bbr
net.core.rmem_max = 26214400
net.core.rmem_default = 4194304
net.core.wmem_max = 16777216
net.core.netdev_max_backlog = 16384
net.core.somaxconn = 4096
net.ipv4.tcp_max_syn_backlog = 8192
net.ipv4.tcp_fastopen = 3
net.ipv4.tcp_slow_start_after_idle = 0
net.netfilter.nf_conntrack_max = 262144
EOF
  modprobe tcp_bbr 2>/dev/null || true
  modprobe nf_conntrack 2>/dev/null || true
  sysctl -q -p "$NET"
  # 3. Disks: Nutanix vdisks are SSD-backed behind the CVM: no reordering in the VM.
  keep "$UDEV"
  cat > "$UDEV" <<'EOF'
# IT Factory (scripts/tune-rocky.sh): no I/O scheduler on virtual disks; the CVM orders the writes.
ACTION=="add|change", KERNEL=="sd[a-z]*|vd[a-z]*", ATTR{queue/scheduler}="none", ATTR{queue/read_ahead_kb}="256"
EOF
  udevadm control --reload && udevadm trigger --subsystem-match=block --action=change
  systemctl enable --now fstrim.timer > /dev/null 2>&1
  # 4. The journal: at most 1 GB.
  keep "$JOURNAL"
  mkdir -p "$(dirname "$JOURNAL")"
  printf '[Journal]\nSystemMaxUse=1G\nMaxRetentionSec=3month\n' > "$JOURNAL"
  systemctl restart systemd-journald
  # 5. Docker: containers keep running while Docker restarts, logs rotated, no userland proxy (published ports by NAT only).
  keep "$DAEMON"
  mkdir -p /etc/docker
  python3 - "$DAEMON" <<'EOF'
import json, os, sys
p = sys.argv[1]
d = json.load(open(p)) if os.path.exists(p) and os.path.getsize(p) else {}
d.update({"live-restore": True, "userland-proxy": False})
d.setdefault("log-driver", "json-file")
d.setdefault("log-opts", {}).update({"max-size": "10m", "max-file": "5"})
d.setdefault("default-ulimits", {}).setdefault("nofile", {"Name": "nofile", "Soft": 65536, "Hard": 65536})
json.dump(d, open(p, "w"), indent=2)
open(p, "a").write("\n")
EOF
  echo
  echo "Done. Each file replaced is kept in $BACK."
  echo "Restart Docker when nobody works (the containers keep running only once live-restore is on, so not this first time):"
  echo "  sudo systemctl restart docker && cd /opt/it-factory && sudo docker compose up -d"
  echo "Then size PostgreSQL: sudo bash scripts/tune-rocky.sh db"
}

db() {
  local mem_mb sb ecs mwm
  mem_mb=$(awk '/MemTotal/ {printf "%d", $2 / 1024}' /proc/meminfo)
  sb=$(( mem_mb / 4 )); [ "$sb" -gt 8192 ] && sb=8192   # a quarter of the memory, 8 GB at most
  ecs=$(( mem_mb / 2 ))                                 # what the server caches for PostgreSQL
  mwm=$(( mem_mb / 20 )); [ "$mwm" -gt 1024 ] && mwm=1024
  docker compose ps -q db > /dev/null 2>&1 && [ -n "$(docker compose ps -q db)" ] || { echo "The database that comes with IT Factory is not running here. With your own PostgreSQL, set these there." >&2; }
  echo "PostgreSQL, for $mem_mb MB of memory: shared_buffers ${sb}MB, effective_cache_size ${ecs}MB, maintenance_work_mem ${mwm}MB, work_mem 16MB."
  docker compose exec -T db psql -v ON_ERROR_STOP=1 -U itfactory -d itfactory -q <<EOF
ALTER SYSTEM SET shared_buffers = '${sb}MB';
ALTER SYSTEM SET effective_cache_size = '${ecs}MB';
ALTER SYSTEM SET maintenance_work_mem = '${mwm}MB';
ALTER SYSTEM SET work_mem = '16MB';
ALTER SYSTEM SET max_wal_size = '4GB';
ALTER SYSTEM SET random_page_cost = 1.1;
ALTER SYSTEM SET effective_io_concurrency = 200;
ALTER SYSTEM SET wal_compression = 'lz4';
EOF
  grep -qE '^PG_SHM_SIZE=' .env && sed -i "s/^PG_SHM_SIZE=.*/PG_SHM_SIZE=1g/" .env || echo "PG_SHM_SIZE=1g" >> .env
  echo "Kept in the database (postgresql.auto.conf), so a replica made from it has them too."
  echo "Restart the database when nobody works: cd /opt/it-factory && sudo docker compose up -d db && sudo docker compose restart db app"
}

undo() {
  [ -d "$BACK" ] || { echo "Nothing to undo: $BACK does not exist."; exit 0; }
  (cd "$BACK" && find . -type f) | while read -r b; do
    f=${b#.}
    if [[ "$f" == *.absent ]]; then rm -f "${f%.absent}"; else cp -a "$BACK$f" "$f"; fi
    echo "Put back: ${f%.absent}"
  done
  tuned-adm profile virtual-guest 2>/dev/null || true
  rm -rf "$(dirname "$PROFILE")" 2>/dev/null || true
  sysctl -q --system || true
  udevadm control --reload && udevadm trigger --subsystem-match=block --action=change || true
  systemctl restart systemd-journald || true
  if [ -n "$(docker compose ps -q db 2>/dev/null)" ]; then
    docker compose exec -T db psql -U itfactory -d itfactory -q -c "ALTER SYSTEM RESET shared_buffers" -c "ALTER SYSTEM RESET effective_cache_size" \
      -c "ALTER SYSTEM RESET maintenance_work_mem" -c "ALTER SYSTEM RESET work_mem" -c "ALTER SYSTEM RESET max_wal_size" -c "ALTER SYSTEM RESET random_page_cost" \
      -c "ALTER SYSTEM RESET effective_io_concurrency" -c "ALTER SYSTEM RESET wal_compression" && echo "PostgreSQL settings back to the defaults."
  fi
  sed -i '/^PG_SHM_SIZE=/d' .env 2>/dev/null || true
  rm -rf "$BACK"
  echo "Undone. Restart Docker and the database when nobody works: sudo systemctl restart docker && cd /opt/it-factory && sudo docker compose up -d"
}

case "${1:-check}" in
  check) check ;;
  apply) apply ;;
  db) db ;;
  undo) undo ;;
  *) echo "Use: check, apply, db or undo" >&2; exit 1 ;;
esac
