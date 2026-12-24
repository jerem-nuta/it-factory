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
#   JOBS     compilers at the same time (default: the number of vCPU)
#   NDB_USER the user NDB signs in with (default: ndb), made with sudo without a password; none: you have yours
@FOR_LINE@#
# Every step ends with its own check. Nothing goes on after a failed one. The log: /var/log/@SET@-build.log
# =====================================================================================================================
set -Eeuo pipefail

SET=@SET@; SYSTEM=@SYSTEM@      # what this script is for
LAYOUT="${LAYOUT:-auto}"; JOBS="${JOBS:-$(nproc)}"; PROXY="${PROXY:-}"
SOFTWARE_DISK="${SOFTWARE_DISK:-}"; DATA_DISKS="${DATA_DISKS:-}"; LOG_DISKS="${LOG_DISKS:-}"; CONFIRM="${CONFIRM:-}"; SOURCES_URL="${SOURCES_URL:-}"; FOR="${FOR:-image}"; PACK="${PACK:-}"; NDB_USER="${NDB_USER:-ndb}"
[ -z "$PROXY" ] || export http_proxy="$PROXY" https_proxy="$PROXY"
export LC_ALL=C.UTF-8 DEBIAN_FRONTEND=noninteractive
for f in /etc/ssl/certs/ca-certificates.crt /etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem; do [ ! -f $f ] || export PIP_CERT=$f; done   # pip trusts what the system trusts

SRC=/opt/src                    # the sources, removed at the end
PG=/opt/pgsql/@PGM@                # PostgreSQL and its extensions, on the software disk
LOG=/var/log/$SET-build.log
STATE=/var/lib/$SET-build       # one small file for each step done
TRY=/var/tmp/$SET-try           # the test databases, removed at the end

# What is built. Each source is a tag of the project's own GitHub; its commit is compared before anything is compiled.
SOURCES='
postgres    https://github.com/postgres/postgres       @PGTAG@        @PGCOMMIT@
pgvector    https://github.com/pgvector/pgvector       v0.8.1          778dacf20c07caf904557a88705142631818d8cb
geos        https://github.com/libgeos/geos            3.14.1          c389f532d25fe6228861d9b19339f9cb57ca4bdb
proj        https://github.com/OSGeo/PROJ              9.7.1           e37c81729a6c52e3ee49ad6ae5bed8f1ab7826e5
gdal        https://github.com/OSGeo/gdal              v3.12.0         b5a9fab4df12cb9e2d1b7db95a5d9902f1cc4720
postgis     https://github.com/postgis/postgis         3.6.1           f533623505f73939a2d25d66ff252fb6619c4ac7
pgbackrest  https://github.com/pgbackrest/pgbackrest   release/2.59.0  f84c8357d49ea9452cd606531e9c4c322c41bc2e
'
SOURCES_HA='
keepalived  https://github.com/acassen/keepalived      v@KEEPALIVED@          @KEEPALIVED_COMMIT@
'
ETCD=@ETCD@                     # its official release file, not built, with its SHA-256
ETCD_SHA=@ETCD_SHA@
KEEPALIVED=@KEEPALIVED@
HAPROXY="${HAPROXY:-@HAPROXY@}"    # from haproxy.org, compared with the SHA-256 published beside it
PATRONI=@PATRONI@
PATRONI_PACKAGES='
certifi==2026.11.20 --hash=sha256:7422df25243767b9877031a2248cb14d09ddac9beee846f4cef3d5c9191d488f
charset-normalizer==3.5.3 --hash=sha256:e5e4785d8a0adeadfbdf75f4efc357911842674651cbafd7e97f69b11ec3cbc6
click==8.5.1 --hash=sha256:8bb5376d2006950386f8c6427613334a2acadc5f559cb80e638d00b4df957e37
dnspython==2.9.2 --hash=sha256:af15f7d385a6ae2fb35a796fde2138004c8c42c7389090e2addc83e3b3340fd8
idna==3.22 --hash=sha256:31a31af1332d71003834bba75d6ace36b5c68932a27e803d745d3fb0e78988e4
packaging==26.4 --hash=sha256:81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2
patroni==@PATRONI@ --hash=sha256:@PATRONI_SHA@
prettytable==3.19.0 --hash=sha256:66d0eaf75f21198e92ce09e59a12c140be76c78b8a89252e7e87ac8994f96383
psutil==7.2.2 --hash=sha256:076a2d2f923fd4821644f5ba89f059523da90dc9014e85f8e45a5774ca5bc6f9
psycopg==3.3.10 --hash=sha256:a0c6910e905c0bf28ece8a5c6374ecacdb21c32938dc376090add4b59b433440
psycopg-binary==3.3.10 --hash=sha256:65e34b4ed6435022128c8a070ef8ae3476590ba7be4b6a4c418189791a90a8f8
py-consul==1.9.0 --hash=sha256:741ce82cd818a8c26962e58714b30ce549f797281014c118357a11141929629e
python-etcd==0.4.5 --hash=sha256:f1b5ebb825a3e8190494f5ce1509fde9069f2754838ed90402a8c11e1f52b8cb
python-dateutil==4.0.0 --hash=sha256:a5e246f79eb80475e691bf93862cead98decd8a498cf53ba0516fcdc0f50dc1c
pyyaml==6.0.5 --hash=sha256:16aa9de7f6e3f71936a4bd131b00fe968a35c5964ae7a2af6395c69686860426
requests==2.34.2 --hash=sha256:2a0d60c172f83ac6ab31e4554906c0f3b3588d37b5cb939b1c061f4907e278e0
setuptools==84.2.1 --hash=sha256:ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2
typing-extensions==4.16.0 --hash=sha256:481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8
tzdata==2026.6 --hash=sha256:0a10eec6e13ef16b627fabed9a5f2ba61a62b1c67f327305f4e7e412a70b4aec
urllib3==2.8.1 --hash=sha256:12e17a1ecf5a4b92c85b50e43c624b039033bf0ffadb98f77cd8e53fa57b0435
wcwidth==0.9.6 --hash=sha256:d71521ccee1bf117a6cc7d1fed8c8d926e908e5b8cda9bc6f84fef386be7233b
wheel==0.48.0 --hash=sha256:3217dcc807155e45db462d7ef2431f5ddda0d7273b700d05a67b271ceb1287ab
ydiff==1.4.2 --hash=sha256:369be623dcde7954d98973fb9db1780d64f0353982bf3ac85818f3d62ff452b0
'

FAILS=0
export PKG_CONFIG_PATH=/usr/local/lib/pkgconfig:/usr/local/lib64/pkgconfig:/usr/local/lib/x86_64-linux-gnu/pkgconfig
say(){ printf '%s\n' "$*"; }
ok(){ printf '  OK    %s\n' "$*"; }
ko(){ printf '  KO    %s\n' "$*"; FAILS=$((FAILS+1)); return 1; }
warn(){ printf '  LOOK  %s\n' "$*"; }
free(){ local x; x=$(ss -ltnH "( sport = :$1 )") && [ -z "$x" ]; }   # nothing listens on this port
systemd(){ [ -d /run/systemd/system ]; }
labels(){ ! command -v restorecon >/dev/null || restorecon -R "$@"; }                          # SELinux: the names it expects
data_at(){ mountpoint -q /pgdata && echo /pgdata/$SET || echo /var/lib/postgresql/$SET; }      # where a first database goes
aspg(){ runuser -u postgres -- env PATH="$PG/bin:/usr/local/bin:/usr/bin:/bin" LC_ALL=C.UTF-8 "$@"; }
is(){ local what="$1" want="$2" got="$3"; [[ "$got" == *"$want"* ]] && ok "$what: $want" || ko "$what: wanted $want, found ${got:-nothing}"; }

# ------------------------------------------------------------------------------------------------------------ the disks
disks_empty(){ # the disks with no partition, no file system, not mounted, not the system's
  local d
  for d in $(lsblk -dnpo NAME,TYPE,RO | awk '$2=="disk" && $3=="0" {print $1}'); do
    case "$d" in /dev/zram*|/dev/fd*|/dev/sr*) continue;; esac
    [ "$(lsblk -nro NAME "$d" | wc -l)" = 1 ] || continue
    [ -z "$(lsblk -dnro MOUNTPOINTS "$d")" ] || continue
    [ -z "$(wipefs -n "$d" 2>/dev/null)" ] || continue
    [ "$(lsblk -bdnro SIZE "$d")" -ge 1000000000 ] || continue
    echo "$d"
  done
}
disks_plan(){ # fills SOFTWARE_DISK, DATA_DISKS and LOG_DISKS from the empty disks
  local e n s; mapfile -t e < <(disks_empty); n=${#e[@]}
  if [ -n "$SOFTWARE_DISK" ]; then
    SOFTWARE_DISK="/dev/${SOFTWARE_DISK#/dev/}"; DATA_DISKS=$(for s in $DATA_DISKS; do echo -n "/dev/${s#/dev/} "; done); LOG_DISKS=$(for s in $LOG_DISKS; do echo -n "/dev/${s#/dev/} "; done)
    for s in $SOFTWARE_DISK $DATA_DISKS $LOG_DISKS; do [[ " ${e[*]} " == *" $s "* ]] || { ko "$s is not an empty disk of this VM. Empty: ${e[*]:-none}"; return 1; }; done
    LAYOUT=named; return 0
  fi
  if [ "$LAYOUT" = auto ]; then case $n in 0) LAYOUT=none;; 1) LAYOUT=software;; 7) LAYOUT=4+2;; *) ko "$n empty disks (${e[*]}): name them with SOFTWARE_DISK, DATA_DISKS and LOG_DISKS"; return 1;; esac; fi
  case "$LAYOUT" in
    none) ;;
    software) [ "$n" -ge 1 ] || { ko "no empty disk for the software"; return 1; }; SOFTWARE_DISK="${e[0]}";;
    4+2) [ "$n" = 7 ] || { ko "4+2 needs 7 empty disks, found $n"; return 1; }
      # by size: the size found 4 times is the data, twice the logs, once the software; all the same size: in the order of the names
      local d z; declare -A of=()
      for d in "${e[@]}"; do z=$(lsblk -bdnro SIZE "$d"); of[$z]="${of[$z]:-}$d "; done
      if [ "${#of[@]}" = 1 ]; then SOFTWARE_DISK="${e[0]}"; DATA_DISKS="${e[*]:1:4}"; LOG_DISKS="${e[*]:5:2}"
      else for z in "${!of[@]}"; do case $(wc -w <<<"${of[$z]}") in 1) SOFTWARE_DISK="${of[$z]% }";; 4) DATA_DISKS="${of[$z]% }";; 2) LOG_DISKS="${of[$z]% }";; esac; done; fi
      [ -n "$SOFTWARE_DISK" ] && [ -n "$DATA_DISKS" ] && [ -n "$LOG_DISKS" ] || { ko "the sizes do not say which disks are for the data: name them with SOFTWARE_DISK, DATA_DISKS and LOG_DISKS"; return 1; };;
    *) ko "LAYOUT is none, software, 4+2 or auto"; return 1;;
  esac
}
disk_make(){ # NAME MOUNT DISK...   one volume over all its disks, striped when there are several
  local name="$1" mount="$2" extra="" opts="defaults,noatime"; shift 2
  [ $# = 1 ] || extra="-i $# -I 1M"
  [ "$name" = soft ] || opts="$opts,nofail"      # a copy made by NDB has no data disk yet: it must still start
  pvcreate -q "$@"
  vgcreate -q "vg_$name" "$@"
  # shellcheck disable=SC2086
  lvcreate -q -y -n "lv_$name" $extra -l 100%FREE "vg_$name"
  mkfs.xfs -q "/dev/vg_$name/lv_$name"
  mkdir -p "$mount"
  echo "UUID=$(blkid -s UUID -o value "/dev/vg_$name/lv_$name") $mount xfs $opts 0 0" >> /etc/fstab
  mount "$mount"; labels "$mount"
}

#@ disks | The disks | Each disk is empty before it is used. The software has its own disk, because an NDB software profile keeps the system and the database software apart. Data and logs, if any, are striped: 4 disks and 2 disks.
do_disks(){
  disks_plan
  if [ "$LAYOUT" = none ]; then warn "no other disk: the software goes on the system disk. NDB wants a disk of its own for it"; mkdir -p /opt/pgsql; return 0; fi
  say "  Will be formatted: $SOFTWARE_DISK (software) ${DATA_DISKS:+| $DATA_DISKS (data)} ${LOG_DISKS:+| $LOG_DISKS (logs)}"
  [ "$CONFIRM" = FORMAT ] || read -rp "  Type FORMAT to go on: " CONFIRM
  [ "$CONFIRM" = FORMAT ] || { ko "nothing was changed"; return 1; }
  if [ "$SYSTEM" = ubuntu ]; then apt-get install -y -qq lvm2 xfsprogs; else dnf install -y -q lvm2 xfsprogs; fi
  # shellcheck disable=SC2086
  { disk_make soft /opt/pgsql $SOFTWARE_DISK
    [ -z "$DATA_DISKS" ] || disk_make data /pgdata $DATA_DISKS
    [ -z "$LOG_DISKS" ] || disk_make log /pgwal $LOG_DISKS; }
}
ok_disks(){
  [ -d /opt/pgsql ] || ko "/opt/pgsql is missing"
  if grep -q ' /opt/pgsql ' /etc/fstab; then findmnt -no SOURCE,FSTYPE,SIZE /opt/pgsql; lvs --noheadings -o lv_name,stripes,lv_size; mountpoint -q /opt/pgsql && ok "/opt/pgsql is on its own disk"; else ok "/opt/pgsql is on the system disk"; fi
}

#@ packages | The packages of @OS@ | The compiler, the headers, and the libraries the programs use when they run. On a golden image most are there already.
do_packages(){
  if [ "$SYSTEM" = ubuntu ]; then
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      build-essential bison flex perl pkg-config cmake ninja-build meson autoconf automake libtool gettext git curl ca-certificates \
      libicu-dev liblz4-dev libzstd-dev libssl-dev libsystemd-dev libreadline-dev zlib1g-dev libxml2-dev libbz2-dev libyaml-dev libssh2-1-dev \
      libsqlite3-dev sqlite3 libtiff-dev libcurl4-openssl-dev libjson-c-dev libprotobuf-c-dev protobuf-c-compiler \
      libpcre2-dev libnl-3-dev libnl-genl-3-dev python3.12-venv lvm2 xfsprogs sshpass iproute2
  else
    # a VM on your own mirror may name these two otherwise: what is missing is then said by the install below, by its name
    rpm -q epel-release >/dev/null || dnf install -y -q epel-release || warn "no epel-release here: libssh2-devel must come from your mirror"
    dnf install -y -q dnf-plugins-core && dnf config-manager --set-enabled crb || warn "no repository named crb here: the -devel packages must come from your mirror"
    dnf install -y -q gcc gcc-c++ make bison flex perl pkgconf-pkg-config cmake ninja-build meson autoconf automake libtool gettext-devel git curl ca-certificates \
      libicu-devel lz4-devel libzstd-devel openssl-devel systemd-devel readline-devel zlib-devel libxml2-devel bzip2-devel libyaml-devel libssh2-devel \
      sqlite-devel sqlite libtiff-devel libcurl-devel json-c-devel protobuf-c-devel protobuf-c-compiler \
      pcre2-devel libnl3-devel lvm2 xfsprogs sshpass iproute procps-ng util-linux
    command -v python3.12 >/dev/null || dnf install -y -q python3.12
  fi
  printf '/usr/local/lib\n/usr/local/lib64\n' > /etc/ld.so.conf.d/usr-local.conf && ldconfig
}
ok_packages(){
  ok "gcc $(gcc -dumpfullversion), $(. /etc/os-release; echo "$PRETTY_NAME")"
  is "python3.12" "3.12" "$(python3.12 --version)"
  command -v sshpass >/dev/null && ok "sshpass, for the clones, patches and restores of NDB"
}

#@ sources | The sources | Each one from the project's own site, at a fixed version. The commit or the SHA-256 is compared: one that differs stops everything. A folder already in /opt/src at the right commit is kept, so the VM can work without the Internet.
do_sources(){
  mkdir -p $SRC/python
  if [ -n "$SOURCES_URL" ]; then curl -fsSL "$SOURCES_URL" | tar -xz -C $SRC && ok "the pack of the sources"; fi
  local name url tag commit list="$SOURCES"
  [ "$SET" = @SINGLE@ ] || list="$list$SOURCES_HA"
  while read -r name url tag commit; do
    [ -n "$name" ] || continue
    [ "$(git -c safe.directory='*' -C $SRC/$name rev-parse HEAD 2>/dev/null)" = "$commit" ] || { rm -rf "${SRC:?}/$name"; git -c advice.detachedHead=false clone -q --depth 1 -b "$tag" "$url" $SRC/$name; }
    git -c safe.directory='*' -C $SRC/$name reset -q --hard      # every file as this commit has it, also from a pack or an earlier try
    [ "$(git -c safe.directory='*' -C $SRC/$name rev-parse HEAD)" = "$commit" ] && ok "$name $tag, commit ${commit:0:12}" || ko "$name $tag is not the commit $commit"
  done <<< "$list"
  [ "$SET" = @SINGLE@ ] || sources_ha
  [ -z "$PACK" ] || pack "$PACK"
}
sources_ha(){
  cd $SRC
  [ -f etcd-v$ETCD-linux-amd64.tar.gz ] || curl -fsSLO https://github.com/etcd-io/etcd/releases/download/v$ETCD/etcd-v$ETCD-linux-amd64.tar.gz
  echo "$ETCD_SHA  etcd-v$ETCD-linux-amd64.tar.gz" | sha256sum --quiet -c - && ok "etcd $ETCD, SHA-256"
  if [ "${HAPROXY_FROM:-site}" = site ]; then
    [ -f haproxy-$HAPROXY.tar.gz ] || curl -fsSLO https://www.haproxy.org/download/${HAPROXY%.*}/src/haproxy-$HAPROXY.tar.gz
    [ -f haproxy.sum ] || curl -fsSL -o haproxy.sum https://www.haproxy.org/download/${HAPROXY%.*}/src/haproxy-$HAPROXY.tar.gz.sha256
    echo "$(grep -oE '^[0-9a-f]{64}' haproxy.sum)  haproxy-$HAPROXY.tar.gz" | sha256sum --quiet -c - && ok "haproxy $HAPROXY, SHA-256"
    rm -rf haproxy && mkdir haproxy && tar -xzf haproxy-$HAPROXY.tar.gz -C haproxy --strip-components=1
  else
    [ -f haproxy/Makefile ] || git -c advice.detachedHead=false clone -q --depth 1 -b "v$HAPROXY" https://github.com/haproxy/haproxy haproxy; warn "haproxy $HAPROXY from GitHub"
  fi
  grep . <<< "$PATRONI_PACKAGES" > patroni.txt; grep -E '^(setuptools|wheel|packaging)==' patroni.txt > tools.txt
  [ "$(ls python | wc -l)" -lt "$(wc -l < patroni.txt)" ] || { ( cd python; while read -r _ h; do echo "${h#--hash=sha256:}"; done < ../patroni.txt | sort > ../want; sha256sum ./* | cut -d' ' -f1 | sort > ../have; ); cmp -s want have && { ok "patroni $PATRONI and its packages: $(ls python | wc -l) files, SHA-256"; return 0; }; }
  rm -rf python pip; mkdir python; python3.12 -m venv $SRC/pip
  $SRC/pip/bin/pip -q --disable-pip-version-check install --require-hashes -r tools.txt
  $SRC/pip/bin/pip -q --disable-pip-version-check download --no-deps --no-build-isolation --require-hashes -d python -r patroni.txt
  ok "patroni $PATRONI and its packages: $(ls python | wc -l) files, SHA-256"
}
ok_sources(){ [ -f $SRC/postgres/configure ] && ok "$(du -sh $SRC | cut -f1) in $SRC"; }
pack(){ # PACK=file: every source at its commit in one file, for a VM that does not reach the Internet (SOURCES_URL). Each one is compared again there
  tar -cz --exclude=./pip --exclude="./*/b" -C $SRC -f "$1.part" . && mv "$1.part" "$1" && sha256sum "$1"
}

#@ geo | GEOS, PROJ and GDAL | PostGIS needs the three, so they come first. GDAL has its basic formats only (GeoTIFF and the like), which is enough for PostGIS and much faster to build.
do_geo(){
  cmake -S $SRC/geos -B $SRC/geos/b -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF -DBUILD_BENCHMARKS=OFF
  ninja -C $SRC/geos/b -j "$JOBS" install
  cmake -S $SRC/proj -B $SRC/proj/b -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF
  ninja -C $SRC/proj/b -j "$JOBS" install
  ldconfig
  cmake -S $SRC/gdal -B $SRC/gdal/b -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/usr/local -DBUILD_TESTING=OFF \
    -DGDAL_BUILD_OPTIONAL_DRIVERS=OFF -DOGR_BUILD_OPTIONAL_DRIVERS=OFF -DBUILD_PYTHON_BINDINGS=OFF
  ninja -C $SRC/gdal/b -j "$JOBS" install
  ldconfig
}
ok_geo(){
  is GEOS 3.14.1 "$(/usr/local/bin/geos-config --version)"
  is PROJ 9.7.1 "$(pkg-config --modversion proj)"
  is GDAL 3.12.0 "$(/usr/local/bin/gdal-config --version)"
}

#@ postgresql | PostgreSQL @PGV@ | Built with TLS, systemd, ICU, LZ4 and Zstandard. Its own regression tests run before it is installed: one that fails stops the build.
do_postgresql(){
  getent passwd postgres >/dev/null || useradd -r -m -d /var/lib/postgresql -s /bin/bash postgres
  cd $SRC/postgres
  ./configure -q --prefix=$PG --with-openssl --with-systemd --with-icu --with-lz4 --with-zstd --with-libxml
  make -s -j "$JOBS" world-bin
  chown -R postgres: $SRC/postgres
  runuser -u postgres -- make -s check
  make -s install-world-bin
  echo "$PG/lib" > /etc/ld.so.conf.d/pg@PGM@.conf && ldconfig
  echo "export PATH=$PG/bin:\$PATH" > /etc/profile.d/pg@PGM@.sh
}
ok_postgresql(){ is PostgreSQL @PGV@ "$($PG/bin/postgres --version)"; is "its options" "--with-openssl" "$($PG/bin/pg_config --configure)"; }

#@ pgvector | pgvector 0.8.1 | OPTFLAGS is empty on purpose: by default pgvector is compiled for the CPU of the build VM only, and a copy on an older CPU would crash.
do_pgvector(){
  cd $SRC/pgvector
  make -s -j "$JOBS" OPTFLAGS="" PG_CONFIG=$PG/bin/pg_config
  make -s OPTFLAGS="" PG_CONFIG=$PG/bin/pg_config install
}
ok_pgvector(){ is pgvector "0.8.1" "$(cat $PG/share/extension/vector.control)"; }

#@ postgis | PostGIS 3.6.1 | With the GEOS, PROJ and GDAL built above.
do_postgis(){
  cd $SRC/postgis
  ./autogen.sh
  ./configure --with-pgconfig=$PG/bin/pg_config --with-geosconfig=/usr/local/bin/geos-config --with-gdalconfig=/usr/local/bin/gdal-config --without-interrupt-tests
  make -s -j "$JOBS"
  make -s install
}
ok_postgis(){ is PostGIS "3.6.1" "$(cat $PG/share/extension/postgis.control)"; [ -z "$(ldd $PG/lib/postgis-3.so | grep "not found")" ] && ok "PostGIS finds its libraries" || ko "a library of PostGIS is missing"; }

#@ pgbackrest | pgBackRest 2.59 | NDB uses it to send the log backups to Nutanix Objects (2.56 to 2.59 for NDB 2.12).
do_pgbackrest(){
  cd $SRC/pgbackrest
  PKG_CONFIG_PATH=$PG/lib/pkgconfig:$PKG_CONFIG_PATH meson setup b --prefix=/usr/local --buildtype=release
  ninja -C b -j "$JOBS" install
  ln -sf /usr/local/bin/pgbackrest /usr/bin/pgbackrest
}
ok_pgbackrest(){ is pgBackRest 2.59 "$(pgbackrest version)"; }

#@ etcd | etcd @ETCD@ | HA only. The official release file: no Go compiler is needed.
do_etcd(){
  cd $SRC && tar -xzf etcd-v$ETCD-linux-amd64.tar.gz
  install -m 755 etcd-v$ETCD-linux-amd64/etcd etcd-v$ETCD-linux-amd64/etcdctl etcd-v$ETCD-linux-amd64/etcdutl /usr/local/bin/
}
ok_etcd(){ is etcd $ETCD "$(/usr/local/bin/etcd --version)"; }

#@ patroni | Patroni @PATRONI@ | HA only. In a Python folder of its own, /opt/patroni: no update of the system can break Patroni. Only the files already compared are used, never the Internet.
do_patroni(){
  rm -rf /opt/patroni && python3.12 -m venv /opt/patroni
  cd $SRC
  /opt/patroni/bin/pip -q --disable-pip-version-check install --no-index --find-links python setuptools wheel packaging
  /opt/patroni/bin/pip -q --disable-pip-version-check install --no-index --find-links python --no-build-isolation "patroni[etcd3,psycopg3]==$PATRONI"
  chmod -R a+rX /opt/patroni
}
ok_patroni(){ is Patroni $PATRONI "$(aspg /opt/patroni/bin/patroni --version)"; aspg /opt/patroni/bin/python -c 'import etcd, psycopg, urllib3, ydiff' && ok "the user postgres can load its packages"; }

#@ haproxy | HAProxy @HAPROXY@ | HA only. @HA_WHY@
do_haproxy(){
  cd $SRC/haproxy
  make -s -j "$JOBS" TARGET=linux-glibc USE_OPENSSL=1 USE_PCRE2=1 USE_SYSTEMD=1
  make -s PREFIX=/usr/local install-bin
  make -s -C admin/systemd PREFIX=/usr/local && install -m 644 admin/systemd/haproxy.service /etc/systemd/system/haproxy.service
  mkdir -p /etc/haproxy /var/lib/haproxy
}
ok_haproxy(){ is HAProxy "$HAPROXY" "$(/usr/local/sbin/haproxy -v)"; }

#@ keepalived | Keepalived @KEEPALIVED@ | HA only. @HA_WHY@
do_keepalived(){
  cd $SRC/keepalived
  [ -x configure ] && [ -f Makefile.in ] || { ./autogen.sh 2>/dev/null || autoreconf -fi; }
  ./configure -q --prefix=/usr/local --sysconfdir=/etc --with-init=systemd --with-systemdsystemunitdir=/etc/systemd/system
  make -s -j "$JOBS"
  make -s install
}
ok_keepalived(){ is Keepalived $KEEPALIVED "$(/usr/local/sbin/keepalived --version 2>&1)"; }

#@ names | The names NDB looks for | HA only. The users etcd and haproxy, the folders, and links in /usr/bin and /usr/sbin.
do_names(){
  getent passwd etcd >/dev/null || useradd -r -M -d /var/lib/etcd -s /usr/sbin/nologin etcd
  getent passwd haproxy >/dev/null || useradd -r -M -d /var/lib/haproxy -s /usr/sbin/nologin haproxy
  install -d -o etcd -g etcd -m 700 /var/lib/etcd; install -d -o etcd -g etcd -m 755 /etc/etcd; install -d -o postgres -g postgres -m 755 /etc/patroni
  local p; for p in patroni patronictl; do ln -sf /opt/patroni/bin/$p /usr/bin/$p; done
  for p in etcd etcdctl; do ln -sf /usr/local/bin/$p /usr/bin/$p; done
  for p in haproxy keepalived; do ln -sf /usr/local/sbin/$p /usr/sbin/$p; ln -sf /usr/local/sbin/$p /usr/bin/$p; done
  if command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; then
    for p in 2379 2380 5432 5433 8008; do firewall-cmd -q --permanent --add-port=$p/tcp; done; firewall-cmd -q --reload
  fi
}
ok_names(){ local p; for p in patroni patronictl etcd etcdctl haproxy keepalived; do env -i PATH=/usr/sbin:/usr/bin sh -c "command -v $p" >/dev/null || ko "$p is not found in /usr/bin or /usr/sbin"; done; ok "patroni, patronictl, etcd, etcdctl, haproxy and keepalived are found"; id etcd >/dev/null && id haproxy >/dev/null && ok "the users etcd and haproxy exist"; }

#@ settings | The settings NDB asks for | @SETTINGS_WHY@
do_settings(){
  if systemd; then systemctl enable --now fstrim.timer; else systemctl --root=/ enable fstrim.timer; fi
  if [ "$SYSTEM" = ubuntu ]; then
    mkdir -p /etc/apparmor.d/disable
    [ ! -f /etc/apparmor.d/usr.sbin.rsyslogd ] || { ln -sf /etc/apparmor.d/usr.sbin.rsyslogd /etc/apparmor.d/disable/; command -v apparmor_parser >/dev/null && apparmor_parser -R /etc/apparmor.d/usr.sbin.rsyslogd 2>/dev/null || true; }
  else
    if grep -qE '^\s*#?\s*use_devicesfile\s*=' /etc/lvm/lvm.conf; then sed -i -E 's/^(\s*)#?\s*use_devicesfile\s*=.*/\1use_devicesfile = 0/' /etc/lvm/lvm.conf; else sed -i -E '0,/^\s*devices\s*\{/s//&\n\tuse_devicesfile = 0/' /etc/lvm/lvm.conf; fi
    local u=/usr/lib/systemd/system/firewalld.service
    if [ -f $u ] && grep -q '^Conflicts=.*nftables' $u; then sed -E '/^Conflicts=/s/ ?nftables\.service//' $u > /etc/systemd/system/firewalld.service; ! systemd || systemctl daemon-reload; fi
  fi
  local d; for d in /opt/pgsql /opt/patroni /usr/local; do [ ! -d $d ] || labels $d; done
}
ok_settings(){
  [ "$(systemctl --root=/ is-enabled fstrim.timer)" = enabled ] && ok "fstrim.timer runs each week" || ko "fstrim.timer is not enabled"
  if [ "$SYSTEM" = ubuntu ]; then [ ! -f /etc/apparmor.d/usr.sbin.rsyslogd ] || { [ -L /etc/apparmor.d/disable/usr.sbin.rsyslogd ] && ok "the AppArmor profile of rsyslogd is off" || ko "the AppArmor profile of rsyslogd is on"; }
  else
    grep -qE '^\s*use_devicesfile = 0' /etc/lvm/lvm.conf && ok "lvm.conf: use_devicesfile = 0" || ko "lvm.conf: use_devicesfile is not 0"
    [ ! -f /etc/systemd/system/firewalld.service ] || ! grep -q '^Conflicts=.*nftables' /etc/systemd/system/firewalld.service && ok "firewalld.service does not name nftables in Conflicts" || ko "firewalld.service names nftables in Conflicts"
  fi
}

#@ ndb | What NDB asks of the VM | Not with FOR=server. What ndb_linux_prechecks.sh, the checks of NDB, looks for and a new VM does not have: the programs it calls, cloud-init, cron, and the user NDB signs in with (NDB_USER, ndb by default), with sudo without a password. That user gets no password here: you give it one, or a key.
do_ndb(){
  local u=$NDB_USER p="" h f
  [[ "$u" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || { ko "NDB_USER=$u is not a user name"; return 1; }
  if [ "$SYSTEM" = ubuntu ]; then
    apt-get install -y -qq --no-install-recommends acl bc cloud-init cron dbus-bin logrotate lsof lsscsi lvm2 make net-tools nftables open-iscsi openssh-server rsync rsyslog sshpass sudo tar unzip wget zip
  else
    # strict=0: a package this release does not have (pcre-devel on 10) is left out, and the check below says it
    ! grep -qE '^VERSION_ID="?1[0-9]' /etc/os-release || p=iptables-nft-services
    dnf install -y -q --setopt=strict=0 acl bc chrony cloud-init cronie dbus-tools initscripts iscsi-initiator-utils libxcrypt-compat logrotate lsof lsscsi lvm2 make net-tools nftables \
      openssh-server pcre-devel python3-libselinux python3-pip rsync rsyslog sshpass sudo tar unzip wget zip $p
  fi
  for p in cloud-init-local cloud-init-main cloud-init-network cloud-init cloud-config cloud-final crond cron; do ! unit $p.service || systemctl --root=/ enable -q $p.service; done
  printf 'postgres %s\n' 'hard cpu unlimited' 'soft cpu unlimited' 'hard memlock unlimited' 'soft memlock unlimited' 'hard as unlimited' 'soft as unlimited' \
    'hard fsize unlimited' 'soft fsize unlimited' 'soft nofile 65536' 'hard nofile 65536' 'soft nproc 192276' 'hard nproc 192276' > /etc/security/limits.d/90-postgres.conf
  [ "$u" != none ] || return 0
  getent group "$u" >/dev/null || groupadd "$u"
  getent passwd "$u" >/dev/null || useradd -m -g "$u" -s /bin/bash "$u"
  f=$(mktemp); printf '%s ALL=(ALL) NOPASSWD: ALL\n' "$u" > "$f"; visudo -cf "$f" >/dev/null; install -o root -g root -m 440 "$f" /etc/sudoers.d/90-ndb; rm -f "$f"
  h=$(getent passwd "$u" | cut -d: -f6)   # umask 0002, first line: a shell that is not a login reads .bashrc, and Ubuntu's stops early
  for f in "$h/.bashrc" "$h/.profile"; do grep -qsE '^umask 0?002$' "$f" || { { echo 'umask 0002'; cat "$f" 2>/dev/null || true; } > "$f.new"; mv "$f.new" "$f"; chown "$u:" "$f"; }; done
}
unit(){ [ -f "/usr/lib/systemd/system/$1" ] || [ -f "/lib/systemd/system/$1" ] || [ -f "/etc/systemd/system/$1" ]; }
ok_ndb(){
  local u=$NDB_USER p s miss=""
  for p in gcc make crontab lvcreate lvscan lvdisplay vgcreate vgscan vgdisplay pvcreate pvscan pvdisplay zip unzip rsync lsof tar wget logrotate rsyslogd dbus-uuidgen lsscsi iscsiadm sshd sshpass; do
    env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin sh -c "command -v $p" >/dev/null || miss+=" $p"; done
  [ -z "$miss" ] && ok "the programs the checks of NDB look for are here: lvm, cron, rsync, zip, lsof, lsscsi, iscsiadm, sshpass and the others" || ko "NDB looks for these programs, and they are missing:$miss"
  if [ "$SYSTEM" != ubuntu ]; then
    python3 -c 'import selinux' 2>/dev/null && ok "python3 has its selinux module (libselinux-python)" || ko "python3 has no selinux module: sudo dnf install python3-libselinux"
    rpm -q pcre-devel >/dev/null 2>&1 || warn "pcre-devel is not in this release: line 45 of the checks of NDB can say NO"
  fi
  command -v cloud-init >/dev/null && [ "$(systemctl --root=/ is-enabled cloud-init-local.service 2>/dev/null)" = enabled ] && [ "$(systemctl --root=/ is-enabled cloud-final.service 2>/dev/null)" = enabled ] \
    && ok "cloud-init is here and starts with the VM: NDB names and addresses a new server with it" || ko "cloud-init is missing, or does not start with the VM"
  s=crond; [ "$SYSTEM" != ubuntu ] || s=cron
  [ "$(systemctl --root=/ is-enabled $s.service 2>/dev/null)" = enabled ] && ok "cron starts with the VM" || ko "$s.service does not start with the VM"
  for p in /tmp /var/tmp; do
    [ "$(stat -c %a $p)" = 1777 ] && [[ ",$(findmnt -no OPTIONS -T $p)," != *,noexec,* ]] && ok "$p is open to all, and programs can run from it" || ko "$p is not in mode 1777, or is mounted noexec: NDB runs its programs from it"; done
  [ "$(getenforce 2>/dev/null || true)" != Enforcing ] || warn "SELinux is enforcing. Line 37 of the checks of NDB wants it permissive. It is your choice: sudo setenforce 0, and SELINUX=permissive in /etc/selinux/config"
  if [ "$u" = none ]; then warn "NDB_USER=none: no user was made for NDB. Yours needs sudo without a password, cron, and the umask 0002"; return 0; fi
  id "$u" >/dev/null 2>&1 || { ko "the user $u does not exist: sudo bash $0 only ndb" || return 1; }
  [ "$(id -gn "$u")" = "$u" ] || warn "the first group of $u is $(id -gn "$u"), not $u: the document of Nutanix wants a group of its name (sudo usermod -g $u $u)"
  ! grep -rqsE '^[[:space:]]*Defaults([[:space:]:@>][^#]*)?[[:space:],]requiretty' /etc/sudoers /etc/sudoers.d && ok "sudo asks for no terminal (no requiretty)" || ko "a Defaults requiretty line is active in /etc/sudoers or /etc/sudoers.d: NDB cannot use sudo. Take it away with visudo"
  if p=$(runuser -u "$u" -- sudo -n sh -c 'echo "$PATH"' 2>/dev/null); then ok "$u has sudo without a password"
    miss=""; for s in /sbin /bin /usr/sbin /usr/bin; do [[ ":$p:" == *":$s:"* ]] || miss+=" $s"; done
    [ -z "$miss" ] && ok "the secure_path of sudo has /sbin, /bin, /usr/sbin and /usr/bin" || ko "the secure_path of sudo misses$miss: NDB wants secure_path = /sbin:/bin:/usr/sbin:/usr/bin in /etc/sudoers"
  else ko "$u has no sudo without a password: sudo bash $0 only ndb"; fi
  [ "$(runuser -l "$u" -c umask 2>/dev/null)" = 0002 ] && ok "the umask of $u is 0002" || ko "the umask of $u is not 0002: sudo bash $0 only ndb"
  s=$(runuser -u "$u" -- crontab -l 2>&1 || true); [[ "$s" != *"not allowed"* ]] && ok "$u may use cron" || ko "$u may not use cron: see /etc/cron.allow and /etc/cron.deny"
  s=$(passwd -S "$u" 2>/dev/null | awk '{print $2}' || true); h=$(getent passwd "$u" | cut -d: -f6)
  [ "$s" = P ] || [ "$s" = PS ] || [ -s "$h/.ssh/authorized_keys" ] || warn "$u has no password and no SSH key yet, and NDB signs in with one of them. A password: sudo passwd $u (none of ; : ! ( ) in it, Nutanix KB-20450)"
}

#@ test | Test: one PostgreSQL | A small database, made for the test and removed after it: TLS, a vector search, a distance on a map, and a backup restored to another folder.
do_test(){
  test_off; rm -rf $TRY; install -d -o postgres -g postgres -m 700 $TRY; cd $TRY
  aspg initdb -D $TRY/db --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -keyout $TRY/db/server.key -out $TRY/db/server.crt 2>/dev/null
  chown postgres: $TRY/db/server.*; chmod 600 $TRY/db/server.key
  cat >> $TRY/db/postgresql.conf <<C
port = 55432
listen_addresses = '127.0.0.1'
unix_socket_directories = '$TRY'
ssl = on
archive_mode = on
archive_command = 'pgbackrest --config=$TRY/pgbackrest.conf --stanza=try archive-push %p'
C
  printf '[global]\nrepo1-path=%s/repo\nlog-path=%s\nlock-path=%s\nrepo1-retention-full=1\nlog-level-console=warn\nstart-fast=y\n[try]\npg1-path=%s/db\npg1-port=55432\npg1-socket-path=%s\n' $TRY $TRY $TRY $TRY $TRY > $TRY/pgbackrest.conf
  aspg pg_ctl -D $TRY/db -l $TRY/log -w start >/dev/null
  local q="aspg psql -h 127.0.0.1 -p 55432 -U postgres -XAtqc" b="aspg pgbackrest --config=$TRY/pgbackrest.conf --stanza=try"
  $q "create extension vector; create extension postgis; create extension postgis_raster; create extension pg_stat_statements"
  is "server" @PGV@ "$($q 'show server_version')"
  is "TLS" t "$(aspg psql "host=127.0.0.1 port=55432 user=postgres dbname=postgres sslmode=require" -XAtqc 'select ssl from pg_stat_ssl where pid=pg_backend_pid()')"
  $q "create table near(id int, v vector(3)); insert into near values (1,'[1,2,3]'),(2,'[4,5,6]'); create index on near using hnsw (v vector_l2_ops)"
  is "pgvector, the nearest row" 2 "$($q "select id from near order by v <-> '[4,5,5]' limit 1")"
  is "PostGIS, Paris to Bordeaux in km" 499 "$($q "select round(st_distance('point(2.3522 48.8566)'::geography,'point(-0.5792 44.8378)'::geography)/1000)")"
  is "PostGIS uses" "3.14.1" "$($q 'select postgis_geos_version()')"
  $b stanza-create; $b --type=full backup
  $q "insert into near values (3,'[7,8,9]')"; $q "select pg_switch_wal()" >/dev/null; $b check && ok "pgBackRest: a full backup, and the logs arrive"
  aspg pg_ctl -D $TRY/db -w stop >/dev/null
  $b --pg1-path=$TRY/back restore; aspg pg_ctl -D $TRY/back -o "-c archive_mode=off" -l $TRY/log2 -w start >/dev/null
  is "the restored copy, rows" 3 "$($q 'select count(*) from near')"
  aspg pg_ctl -D $TRY/back -w stop >/dev/null
}
ok_test(){ free 55432 && ok "the test database is stopped" || ko "the test database still runs"; }

#@ test-ha | Test: the HA parts together | HA only. Three PostgreSQL servers on this VM for a minute, under Patroni and etcd, with HAProxy in front. The leader is killed: another one must take the writes, with no row lost. NDB makes the real cluster; this only proves that the programs work together.
do_test-ha(){
  test_off; rm -rf $TRY; install -d -o postgres -g postgres -m 700 $TRY; cd $TRY
  local n q leader got t0
  aspg etcd --data-dir $TRY/etcd --listen-client-urls http://127.0.0.1:52379 --advertise-client-urls http://127.0.0.1:52379 --listen-peer-urls http://127.0.0.1:52380 \
    --initial-advertise-peer-urls http://127.0.0.1:52380 --initial-cluster default=http://127.0.0.1:52380 > $TRY/etcd.log 2>&1 &
  for n in 1 2 3; do cat > $TRY/p$n.yml <<Y
scope: try
name: db$n
restapi: {listen: "127.0.0.1:5800$n", connect_address: "127.0.0.1:5800$n"}
etcd3: {hosts: "127.0.0.1:52379"}
bootstrap:
  dcs: {ttl: 20, loop_wait: 5, retry_timeout: 5, synchronous_mode: true, postgresql: {use_pg_rewind: true, parameters: {max_connections: 50}}}
  initdb: [{encoding: UTF8}, data-checksums, {auth-local: trust}, {auth-host: trust}]
postgresql:
  listen: "127.0.0.1:5543$n"
  connect_address: "127.0.0.1:5543$n"
  data_dir: $TRY/db$n
  bin_dir: $PG/bin
  pgpass: $TRY/pgpass$n
  pg_hba: ["local all all trust", "host all all 127.0.0.1/32 trust", "host replication all 127.0.0.1/32 trust"]
  authentication: {superuser: {username: postgres}, replication: {username: repl}}
  parameters: {unix_socket_directories: $TRY}
Y
    sleep 1; aspg bash -c "echo \$\$ > $TRY/p$n.pid; exec patroni $TRY/p$n.yml" > $TRY/p$n.log 2>&1 &
  done
  { printf 'defaults\n mode tcp\n timeout connect 3s\n timeout client 60s\n timeout server 60s\nlisten primary\n bind 127.0.0.1:55000\n option httpchk GET /primary\n http-check expect status 200\n default-server inter 1s fall 2 rise 1 on-marked-down shutdown-sessions\n'
    for n in 1 2 3; do echo " server db$n 127.0.0.1:5543$n check port 5800$n"; done; } > $TRY/ha.cfg
  haproxy -c -q -f $TRY/ha.cfg && haproxy -D -p $TRY/ha.pid -f $TRY/ha.cfg
  q="aspg env PGCONNECT_TIMEOUT=2 psql -h 127.0.0.1 -p 55000 -U postgres -XAtqc"
  # a synchronous copy first: without one Patroni rightly refuses to change the leader, because rows could be lost
  for _ in $(seq 1 60); do got=$(aspg patronictl -c $TRY/p1.yml list 2>/dev/null || true); [[ "$got" == *"Sync Standby"* ]] && [ "$(grep -c streaming <<< "$got")" = 2 ] && break; sleep 2; done
  aspg patronictl -c $TRY/p1.yml list
  $q "create table t(id int); insert into t values (1),(2)"
  leader=$($q "select right(current_setting('port'),1)"); ok "the leader is db$leader, with a synchronous copy; two rows written through HAProxy"
  t0=$(date +%s); kill -9 "$(cat $TRY/p$leader.pid)" "$(head -1 $TRY/db$leader/postmaster.pid)"
  got=""; for _ in $(seq 1 120); do got=$($q "insert into t values (3) returning right(current_setting('port'),1)" 2>/dev/null | head -1) || true; [ -n "$got" ] && break; sleep 0.5; done
  [ -n "$got" ] && [ "$got" != "$leader" ] && ok "db$leader killed: db$got takes the writes after $(( $(date +%s) - t0 )) s" || ko "no new leader"
  is "rows, none lost" 3 "$($q 'select count(*) from t')"
}
ok_test-ha(){ test_off; local p; for p in 52379 55000 55431 55432 55433 58001 58002 58003; do free $p || ko "the test cluster still listens on $p"; done; ok "the test cluster is stopped"; }
test_off(){ # stops only what the tests started, found by its test folder
  pgrep -f "$TRY/" >/dev/null || return 0
  pkill -TERM -f "patroni $TRY/" || true; sleep 4; [ ! -f $TRY/ha.pid ] || kill "$(cat $TRY/ha.pid)" 2>/dev/null || true
  pkill -TERM -f -- "--data-dir $TRY/etcd" || true; pkill -INT -f -- "-D $TRY/" || true; sleep 3
}

#@ off | All services off | PostgreSQL, Patroni, etcd, HAProxy and Keepalived are installed, stopped, and do not start with the VM. NDB starts them itself; a copy that boots with PostgreSQL already running makes the deployment fail.
do_off(){
  local s
  for s in postgresql patroni etcd haproxy keepalived; do
    [ -n "$(systemctl --root=/ list-unit-files --no-legend "$s.service" 2>/dev/null)" ] || continue
    if systemd; then systemctl disable --now "$s.service"; else systemctl --root=/ disable "$s.service"; fi
  done
  ! systemd || systemctl daemon-reload
}
ok_off(){ services_are_off; }
services_are_off(){
  local s p st
  for s in postgresql patroni etcd haproxy keepalived; do
    st=$(systemctl --root=/ is-enabled "$s.service" 2>/dev/null || true); [ "$st" != enabled ] || ko "$s starts with the VM"
    ! systemd || [ "$(systemctl is-active "$s.service")" != active ] || ko "$s is running"
  done; ok "no database or HA service starts with the VM"
  for p in 5432 5433 2379 2380 8008; do free $p || ko "something listens on $p"; done; ok "nothing listens on 5432, 5433, 2379, 2380, 8008"
}

#@ server | A server to use now | Only with FOR=server, for the single instance. A first database, started now and with the VM. The database user postgres has no password: it answers to the user postgres of the VM only. Everybody else signs in with a password, from the subnets of the VM.
do_server(){
  local d w=""; d=$(data_at)
  if [ ! -f "$d/PG_VERSION" ]; then
    install -d -o postgres -g postgres -m 700 "$d"; ! mountpoint -q /pgwal || { install -d -o postgres -g postgres -m 700 /pgwal/$SET; w="--waldir=/pgwal/$SET"; }
    # shellcheck disable=SC2086
    aspg initdb -D "$d" $w --auth-local=peer --auth-host=scram-sha-256 --encoding=UTF8 --locale=C.UTF-8 --data-checksums
    echo "listen_addresses = '*'" >> "$d/postgresql.conf"; echo "host all all samenet scram-sha-256" >> "$d/pg_hba.conf"
  fi
  cat > /etc/systemd/system/postgresql.service <<U
[Unit]
Description=PostgreSQL @PGM@, $SET
After=network-online.target
Wants=network-online.target
RequiresMountsFor=$d
[Service]
Type=notify
User=postgres
ExecStart=$PG/bin/postgres -D $d
ExecReload=/bin/kill -HUP \$MAINPID
KillMode=mixed
KillSignal=SIGINT
TimeoutSec=infinity
[Install]
WantedBy=multi-user.target
U
  systemctl daemon-reload; systemctl enable --now postgresql.service
  ! { command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1; } || { firewall-cmd -q --permanent --add-port=5432/tcp; firewall-cmd -q --reload; }
}
ok_server(){
  [ "$(systemctl is-enabled postgresql.service)" = enabled ] && [ "$(systemctl is-active postgresql.service)" = active ] && ok "PostgreSQL runs, and starts with the VM" || ko "PostgreSQL does not run, or does not start with the VM"
  is "it answers" @PGV@ "$(aspg psql -d postgres -XAtqc 'show server_version')"; ok "its data: $(aspg psql -d postgres -XAtqc 'show data_directory')"
  say "  A first user: sudo -u postgres $PG/bin/createuser --createdb --pwprompt NAME"
}

#@ clean | Clean | The sources and the tests are removed. What stays: the programs, the log, and /opt/pgsql/BUILD.txt, which says what was built and from which commits.
do_clean(){
  { echo "$SET, built on $(date '+%Y-%m-%d %H:%M') on $(. /etc/os-release; echo "$PRETTY_NAME")"; echo "$SOURCES"; [ "$SET" = @SINGLE@ ] || { echo "$SOURCES_HA"; echo "etcd $ETCD"; echo "haproxy $HAPROXY"; echo "$PATRONI_PACKAGES"; }; } | grep . > /opt/pgsql/BUILD.txt
  cd /; rm -rf $SRC $TRY; if [ "$SYSTEM" = ubuntu ]; then apt-get clean; else dnf clean all -q; fi
  chown -R postgres: $PG                 # NDB: the software belongs to the user who runs the database
}
ok_owner(){ [ "$(stat -c %U $PG/bin)" = "postgres" ] && ok "$PG belongs to postgres, as NDB asks" || ko "$PG does not belong to postgres: sudo chown -R postgres: $PG"; }
ok_clean(){ [ ! -e $SRC ] && [ -s /opt/pgsql/BUILD.txt ] && ok "the sources are gone; /opt/pgsql/BUILD.txt says what was built"; }

# ------------------------------------------------------------------------------------------------------ the checks before
check(){
  say "== The VM"; local bad=0 f m
  . /etc/os-release; [[ "$ID $VERSION_ID" == @OS_MATCH@ ]] && ok "$PRETTY_NAME" || { ko "this script is for @OS@, not $PRETTY_NAME" || bad=1; }
  [ "$(uname -m)" = x86_64 ] && ok "x86_64" || { ko "this script is for x86_64" || bad=1; }
  m=$(awk '/MemTotal/{print int($2/1024/1024+0.5)}' /proc/meminfo); [ "$m" -ge 4 ] && ok "$(nproc) vCPU, $m GB of memory" || { ko "$m GB of memory: 4 GB at least" || bad=1; }
  f=$(df -BG --output=avail / | tail -1 | tr -dc 0-9); [ "$f" -ge 12 ] && ok "$f GB free on /" || { ko "$f GB free on /: 12 GB at least" || bad=1; }
  if free 5432 && free 2379 && free 2380 && free 8008; then ok "no database runs here"; else ko "a database or an etcd already runs here" || bad=1; fi
  if [ -n "$SOURCES_URL" ]; then curl -fsSL -r 0-0 -o /dev/null --max-time 15 "$SOURCES_URL" && ok "reaches the pack of the sources" || { ko "does not reach the pack of the sources" || bad=1; }
  else for f in 'https://github.com/postgres/postgres/info/refs?service=git-upload-pack' $([ "$SET" = @SINGLE@ ] || echo https://pypi.org/simple/patroni/ https://www.haproxy.org/); do
    curl -fsSL -o /dev/null --max-time 15 "$f" 2>/dev/null && ok "reaches ${f%/postgres/postgres*}" || warn "does not reach ${f%/postgres/postgres*}: set PROXY, or put the sources in $SRC first"; done; fi
  say "== The disks"; lsblk -do NAME,SIZE,TYPE,MOUNTPOINTS | grep -v loop || true
  if disks_plan; then case "$LAYOUT" in none) warn "no empty disk: the software would go on the system disk";; *) ok "software: $SOFTWARE_DISK"; [ -z "$DATA_DISKS" ] || ok "data, striped: $DATA_DISKS"; [ -z "$LOG_DISKS" ] || ok "logs, striped: $LOG_DISKS";; esac; else bad=1; fi
  [ $bad = 0 ] && say "Ready. Nothing was changed." || { say "Not ready. Nothing was changed."; return 1; }
}
look(){ # for IT Factory: the facts of the VM, one a line, then the check. Changes nothing
  local d e u; . /etc/os-release; echo "os|$ID|$VERSION_ID|$PRETTY_NAME"; echo "name|$(hostname)"; echo "cpu|$(nproc)"; echo "memory|$(awk '/MemTotal/{print $2*1024}' /proc/meminfo)"
  echo "free|$(df -B1 --output=avail / | tail -1 | tr -dc 0-9)"; echo "gcc|$(gcc -dumpfullversion 2>/dev/null || true)"; echo "python|$(python3.12 --version 2>/dev/null || true)"
  e=" $(disks_empty | tr '\n' ' ') "
  for d in $(lsblk -dnpo NAME,TYPE | awk '$2=="disk"{print $1}'); do
    case "$d" in /dev/zram*|/dev/fd*) continue;; esac
    u=used; [[ "$e" != *" $d "* ]] || u=empty; [[ " $(lsblk -nlo MOUNTPOINTS "$d" | tr '\n' ' ') " != *" / "* ]] || u=system
    echo "disk|${d#/dev/}|$(lsblk -bdnro SIZE "$d")|$u"
  done
  echo ---; check
}
# ------------------------------------------------------------------------------------------------------- the final tests
validate(){ # every test is done, also after one that is KO
  local n=0 bad=0 s; say "== The final tests of $SET, $(date '+%Y-%m-%d %H:%M'), $(uptime -p 2>/dev/null || true)"
  group(){ FAILS=0; "$@" || FAILS=$((FAILS+1)); n=$((n+1)); [ $FAILS = 0 ] || bad=$((bad+1)); }
  for s in $(steps); do case $s in sources|packages|test|test-ha|clean|off|ndb) ;; *) group "ok_$s";; esac; done
  [ "$FOR" = server ] || group services_are_off
  group ok_clean; group ok_owner
  libraries(){ [ -z "$(ldd "$1" | grep "not found")" ] && ok "$1 finds its libraries" || ko "$1 misses a library"; }
  for s in $PG/bin/postgres /usr/local/bin/pgbackrest $([ "$SET" = @SINGLE@ ] || echo /usr/local/sbin/haproxy /usr/local/sbin/keepalived); do group libraries "$s"; done
  [ "$FOR" = server ] || { say "== Is it ready for NDB?"; group ok_ndb; }
  [ $bad = 0 ] && say "ALL GOOD: $n groups of tests" || { say "$bad of $n groups of tests are KO"; return 1; }
}
# ------------------------------------------------------ a database to register the VM in NDB, if NDB asks for one that runs
register_on(){
  local d w=""; d=$(data_at)
  if [ ! -f "$d/PG_VERSION" ]; then
    local p; read -rsp "  A password for the database user postgres: " p; echo; [ ${#p} -ge 12 ] || { ko "12 characters at least"; return 1; }
    install -d -o postgres -g postgres -m 700 "$d"; ! mountpoint -q /pgwal || { install -d -o postgres -g postgres -m 700 /pgwal/$SET; w="--waldir=/pgwal/$SET"; }
    aspg initdb -D "$d" $w --auth-local=peer --auth-host=scram-sha-256 --encoding=UTF8 --data-checksums --pwfile=<(printf '%s' "$p") >/dev/null
  fi
  aspg pg_ctl -D "$d" -l "$d/log" -w start >/dev/null && ok "PostgreSQL runs on port 5432, its data in $d. PG Home for NDB: $PG. It does not start with the VM"
  say "  Once NDB has registered the VM: sudo bash $0 register-off"
}
register_off(){ local d; for d in /pgdata/$SET /var/lib/postgresql/$SET; do [ ! -f "$d/postmaster.pid" ] || aspg pg_ctl -D "$d" -m fast -w stop >/dev/null; done; free 5432 && ok "PostgreSQL is stopped" || ko "something still listens on 5432"; }
steps(){ local n=ndb; [ "$FOR" != server ] || n=""
  if [ "$SET" = @SINGLE@ ]; then echo disks packages sources geo postgresql pgvector postgis pgbackrest settings $n test "$([ "$FOR" = server ] && echo server || echo off)" clean
  else echo disks packages sources geo postgresql pgvector postgis pgbackrest etcd patroni haproxy keepalived names settings ndb test test-ha off clean; fi; }
run(){
  local s="$1" t=$SECONDS; CURRENT=$s; say ""; say "== $s, $(date '+%H:%M:%S')"
  if [ "$s" = disks ] || [ "$s" = sources ] || [[ "$s" == test* ]]; then "do_$s"; else "do_$s" >> "$LOG.$s" 2>&1; fi
  "ok_$s"; mkdir -p $STATE; echo $((SECONDS-t)) > "$STATE/$s"; say "   done in $((SECONDS-t)) s"
}
failed(){ trap - ERR; exec >&3 2>&1; say ""; say "STOPPED at the step ${CURRENT:-?}. Nothing after it was done."; [ ! -f "$LOG.${CURRENT:-}" ] || { say "The end of its log, $LOG.$CURRENT:"; tail -15 "$LOG.$CURRENT"; }; say "Once it is fixed: sudo bash $0 from ${CURRENT:-check}"; }

[ "$(id -u)" = 0 ] || { say "Run it with sudo."; exit 1; }
case "${1:-}" in
  check) check; exit;;
  look) look; exit;;
  steps) steps | tr ' ' '\n'; exit;;
  register-on) register_on; exit;;
  register-off) register_off; exit;;
  validate) validate 2>&1 | tee -a "$LOG"; exit "${PIPESTATUS[0]}";;
  all|from|only) ;;
  *) sed -n '2,/^# ====*$/p' "$0"; exit 1;;
esac
exec > >(tee -a "$LOG") 2>&1; exec 3>&1
trap failed ERR
START=$SECONDS
case "$1" in
  all) check; for s in $(steps); do run "$s"; done;;
  only) run "${2:?a step}"; exit 0;;
  from) go=0; for s in $(steps); do [ "$s" != "${2:?a step}" ] || go=1; [ $go = 0 ] || run "$s"; done; [ $go = 1 ] || { say "no step $2"; exit 1; };;
esac
say ""; validate
say ""; say "Built in $(( (SECONDS-START)/60 )) min. Now restart the VM, then: sudo bash $0 validate"
