#: settings
DB=@DB@                         # MariaDB Community Server, with mariadb-backup
DBUSER=mysql; UNIT=mariadb.service; UNITS="mariadb.service mysqld.service mysql.service"; PORTS="3306"
STEPS="mariadb names"; TESTS="test"; NEED_GB=4; NEED_DISK=16
PROGRAMS="$SOFT/bin/mariadbd $SOFT/bin/mariadb $SOFT/bin/mariadb-backup"
CNF=/etc/$SET.cnf               # the settings of a first database, when this VM is a server to use now
SOURCES='
mariadb     https://github.com/MariaDB/server          mariadb-@DB@   @COMMIT@ libmariadb
fmt         https://github.com/fmtlib/fmt              @FMT@
'
FILES=''
SITES="https://github.com/MariaDB/server/info/refs?service=git-upload-pack"
#: packages
#@ packages | The packages of @OS@ | The compiler, the headers, and the libraries MariaDB uses when it runs. On a golden image most are there already.
do_packages(){
  if [ "$SYSTEM" = ubuntu ]; then
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      build-essential bison perl pkg-config cmake ninja-build git curl ca-certificates \
      libssl-dev libncurses-dev libaio-dev liburing-dev libnuma-dev libsystemd-dev libpcre2-dev zlib1g-dev libpam0g-dev lvm2 xfsprogs sshpass iproute2
  else
    dnf install -y -q dnf-plugins-core && dnf config-manager --set-enabled crb || warn "no repository named crb here: the -devel packages must come from your mirror"
    dnf install -y -q gcc gcc-c++ make bison perl pkgconf-pkg-config cmake ninja-build git curl ca-certificates \
      openssl openssl-devel ncurses-devel libaio-devel liburing-devel numactl-devel systemd-devel pcre2-devel zlib-devel pam-devel lvm2 xfsprogs iproute procps-ng util-linux
    command -v sshpass >/dev/null || dnf install -y -q sshpass || { dnf install -y -q epel-release && dnf install -y -q sshpass; }
  fi
}
ok_packages(){ ok "gcc $(gcc -dumpfullversion), $(. /etc/os-release; echo "$PRETTY_NAME")"; command -v sshpass >/dev/null && ok "sshpass, for the clones and restores of NDB"; }
cpu_ok(){ return 0; }

#: steps
#@ mariadb | MariaDB @DB@ | Built from its source with the TLS library of the system, systemd, NUMA and mariadb-backup. The engines that NDB does not use (ColumnStore, RocksDB, Spider, Mroonga, CONNECT and others) and Galera are left out: a smaller image, built faster.
do_mariadb(){
  getent group mysql >/dev/null || groupadd -r mysql; getent passwd mysql >/dev/null || useradd -r -g mysql -d /var/lib/mysql -s /sbin/nologin mysql
  rm -rf $SRC/build
  local p no=""; for p in COLUMNSTORE ROCKSDB SPIDER MROONGA CONNECT OQGRAPH SPHINX S3 AWS_KEY_MANAGEMENT HASHICORP_KEY_MANAGEMENT CRACKLIB_PASSWORD_CHECK AUTH_GSSAPI; do no="$no -DPLUGIN_$p=NO"; done
  # shellcheck disable=SC2086
  cmake -S $SRC/mariadb -B $SRC/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DINSTALL_LAYOUT=STANDALONE -DCMAKE_INSTALL_PREFIX=$SOFT -DINSTALL_SYSCONFDIR=/etc \
    -DMYSQL_DATADIR=/var/lib/mysql -DMYSQL_UNIX_ADDR=/var/lib/mysql/mysql.sock -DWITH_SSL=system -DWITH_SYSTEMD=yes -DWITH_NUMA=ON -DWITH_PCRE=system -DWITH_ZLIB=system \
    -DWITH_LIBFMT=system -DLIBFMT_INCLUDE_DIR=$SRC/fmt/include -DWITH_MARIABACKUP=ON -DWITH_WSREP=OFF -DWITH_UNIT_TESTS=OFF -DGIT_SUBMODULE_UPDATE=OFF -DUPDATE_SUBMODULES=OFF $no
  ninja -C $SRC/build -j "$JOBS"
  install -d -m 755 /etc/my.cnf.d                 # the /etc/my.cnf that comes with MariaDB reads this folder: without it no program of MariaDB starts
  ninja -C $SRC/build install
  rm -rf $SOFT/mariadb-test $SOFT/mysql-test $SOFT/sql-bench
}
ok_mariadb(){ is MariaDB "@DB@-MariaDB" "$($SOFT/bin/mariadbd --version)"; is mariadb-backup "@DB@" "$($SOFT/bin/mariadb-backup --version 2>&1)"; }

#@ names | The names NDB looks for | The user mysql, the folders of the data and of the socket, and links in /usr/bin and /usr/sbin, under the new names and the old ones (mysqld, mysql, mysqldump).
do_names(){
  install -d -o mysql -g mysql -m 755 /var/lib/mysql; echo 'd /run/mysqld 0755 mysql mysql -' > /etc/tmpfiles.d/mysqld.conf; install -d -o mysql -g mysql -m 755 /run/mysqld
  local p; for p in mariadbd:mysqld mariadb:mysql mariadb-admin:mysqladmin mariadb-dump:mysqldump mariadb-binlog:mysqlbinlog mariadb-backup:mariabackup mariadb-check:mysqlcheck mariadb-upgrade:mysql_upgrade; do
    [ -e "$SOFT/bin/${p#*:}" ] || ln -s "${p%:*}" "$SOFT/bin/${p#*:}"
    ln -sf "$SOFT/bin/${p%:*}" "/usr/bin/${p%:*}"; ln -sf "$SOFT/bin/${p#*:}" "/usr/bin/${p#*:}"; done
  ln -sf $SOFT/bin/mariadbd /usr/sbin/mariadbd; ln -sf $SOFT/bin/mysqld /usr/sbin/mysqld
  echo "export PATH=$SOFT/bin:$SOFT/scripts:\$PATH" > /etc/profile.d/$SET.sh
  echo "$SOFT/lib" > /etc/ld.so.conf.d/$SET.conf && ldconfig
}
ok_names(){ local p; for p in mariadbd mariadb mariadb-dump mariadb-binlog mariadb-backup mysqld mysql mysqldump mysqlbinlog mariabackup; do env -i PATH=/usr/sbin:/usr/bin sh -c "command -v $p" >/dev/null || ko "$p is not found in /usr/bin or /usr/sbin"; done; [ $FAILS != 0 ] || ok "mariadbd, mariadb, mariadb-dump, mariadb-binlog and mariadb-backup are found, and the user mysql is there"; }

#: test
try_up(){ # N PORT   a test server, stopped at the end of the test
  asdb mariadbd --no-defaults --datadir=$TRY/db$1 --port="$2" --bind-address=127.0.0.1 --socket=$TRY/$1.sock --pid-file=$TRY/$1.pid --log-error=$TRY/$1.log --server-id="$1" --log-bin=bin --innodb-buffer-pool-size=128M \
    --ssl-cert=$TRY/tls.crt --ssl-key=$TRY/tls.key >/dev/null 2>&1 &
  for _ in $(seq 90); do asdb mariadb-admin --no-defaults --socket=$TRY/$1.sock -u root ping >/dev/null 2>&1 && return 0; sleep 1; done; tail -5 $TRY/$1.log; return 1
}
sql(){ asdb mariadb --no-defaults --socket=$TRY/$1.sock -u root -BN -e "$2"; }
try_down(){ asdb mariadb-admin --no-defaults --socket=$TRY/$1.sock -u root shutdown >/dev/null 2>&1; for _ in $(seq 60); do [ -e $TRY/$1.pid ] || return 0; sleep 1; done; return 1; }

#@ test | Test: one MariaDB | A small database, made for the test and removed after it: TLS, a dump, the logs played again to a point in time, and a backup with mariadb-backup restored into another folder.
do_test(){
  test_off; rm -rf $TRY; install -d -o mysql -g mysql -m 700 $TRY; cd $TRY
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=127.0.0.1 -keyout $TRY/tls.key -out $TRY/tls.crt 2>/dev/null; chown mysql: $TRY/tls.*
  asdb $SOFT/scripts/mariadb-install-db --no-defaults --basedir=$SOFT --datadir=$TRY/db1 --auth-root-authentication-method=normal --skip-test-db > $TRY/init.log; try_up 1 53306
  is "server" "@DB@-MariaDB" "$(sql 1 'select version()')"
  sql 1 "create user t@'127.0.0.1' identified by 'Try-Only-1' require ssl; grant all on *.* to t@'127.0.0.1'; create database shop; create table shop.orders(id int primary key, v varchar(20)) engine=innodb; insert into shop.orders values (1,'one'),(2,'two')"
  is "TLS" "TLSv1" "$(asdb mariadb --no-defaults -h 127.0.0.1 -P 53306 -u t --password=Try-Only-1 --ssl --ssl-verify-server-cert=0 -BN -e "show status like 'Ssl_version'")"
  asdb bash -c "mariadb-dump --no-defaults --socket=$TRY/1.sock -u root --single-transaction --master-data=2 --databases shop > $TRY/dump.sql"
  sql 1 "insert into shop.orders values (3,'three')"; local file pos; read -r file pos <<< "$(sed -n "s/^-- CHANGE MASTER TO MASTER_LOG_FILE='\([^']*\)', MASTER_LOG_POS=\([0-9]*\);/\1 \2/p" $TRY/dump.sql | head -1)"
  local stop; stop=$(sql 1 "show master status" | cut -f2); sql 1 "drop table shop.orders"
  asdb bash -c "mariadb --no-defaults --socket=$TRY/1.sock -u root < $TRY/dump.sql; mariadb-binlog --no-defaults --start-position=$pos --stop-position=$stop $TRY/db1/$file | mariadb --no-defaults --socket=$TRY/1.sock -u root"
  is "the dump, then the logs up to the moment before the table was dropped, rows" 3 "$(sql 1 'select count(*) from shop.orders')"
  asdb mariadb-backup --no-defaults --backup --target-dir=$TRY/db2 --socket=$TRY/1.sock --user=root --datadir=$TRY/db1 >> $TRY/backup.log 2>&1
  asdb mariadb-backup --no-defaults --prepare --target-dir=$TRY/db2 >> $TRY/backup.log 2>&1
  try_down 1; try_up 2 53306
  is "the backup restored, rows" 3 "$(sql 2 'select count(*) from shop.orders')"; try_down 2
}
ok_test(){ free 53306 && ok "the test database is stopped" || ko "the test database still runs"; }
test_off(){ pkill -9 -f "mariadbd --no-defaults --datadir=$TRY/" 2>/dev/null || true; }

#: server
#@ server | A server to use now | Only with FOR=server. A first database, started now and with the VM. The database user root has no password: it answers to root of the VM only. Everybody else signs in with a password.
do_server(){
  local d; d=$(data_at); test_off
  if [ ! -d "$d/mysql" ]; then
    install -d -o mysql -g mysql -m 750 "$d"; maria_conf "$d"
    asdb $SOFT/scripts/mariadb-install-db --defaults-file=$CNF --basedir=$SOFT --auth-root-authentication-method=socket --auth-root-socket-user=root --skip-test-db
  fi
  cat > /etc/systemd/system/$UNIT <<U
[Unit]
Description=MariaDB @DB@, $SET
After=network-online.target
Wants=network-online.target
RequiresMountsFor=$d
[Service]
Type=notify
User=mysql
Group=mysql
RuntimeDirectory=mysqld
RuntimeDirectoryPreserve=yes
ExecStart=$SOFT/bin/mariadbd --defaults-file=$CNF
ExecReload=/bin/kill -HUP \$MAINPID
KillSignal=SIGTERM
SendSIGKILL=no
LimitNOFILE=65535
Restart=on-abort
TimeoutStartSec=900
TimeoutStopSec=900
[Install]
WantedBy=multi-user.target
U
  systemctl daemon-reload; systemctl enable --now $UNIT; open_port 3306
}
maria_conf(){ # DATADIR   the settings of a first database: its memory from the memory of the VM
  local logs="$1"; ! mountpoint -q $LOGS || { logs=$LOGS/$SET; install -d -o mysql -g mysql -m 750 "$logs"; }
  cat > $CNF <<C
[mariadbd]
datadir=$1
socket=/var/lib/mysql/mysql.sock
pid-file=/run/mysqld/mysqld.pid
log-error=$1/error.log
log-bin=$logs/binlog
server-id=1
innodb_buffer_pool_size=$(( MEMORY*1024/2 ))M
bind-address=*
[client]
socket=/var/lib/mysql/mysql.sock
C
}
server_says(){ mariadb --defaults-file=$CNF -u root -BN -e 'select version()'; }

#: register
register_on(){
  local d p; d=$(data_at)
  if [ ! -d "$d/mysql" ]; then
    read -rsp "  A password for the database user root: " p || true; echo; [[ "$p" =~ ^[A-Za-z0-9._-]{12,}$ ]] || { ko "12 characters at least: letters, digits, dot, dash and underscore"; return 1; }
    install -d -o mysql -g mysql -m 750 "$d"; maria_conf "$d"; printf "alter user root@localhost identified by '%s';\n" "$p" > /run/mysqld/first.sql; chown mysql: /run/mysqld/first.sql; chmod 600 /run/mysqld/first.sql
    asdb $SOFT/scripts/mariadb-install-db --defaults-file=$CNF --basedir=$SOFT --auth-root-authentication-method=normal --skip-test-db >/dev/null
    systemd-run -q --collect --unit=$SET-register -p User=mysql -p Type=notify $SOFT/bin/mariadbd --defaults-file=$CNF --init-file=/run/mysqld/first.sql; rm -f /run/mysqld/first.sql
  else systemd-run -q --collect --unit=$SET-register -p User=mysql -p Type=notify $SOFT/bin/mariadbd --defaults-file=$CNF; fi
  ok "MariaDB runs on port 3306, its data in $d. Software home for NDB: $SOFT. It does not start with the VM"
  say "  Once NDB has registered the VM: sudo bash $0 register-off"
}
register_off(){ systemctl stop $SET-register 2>/dev/null || true; free 3306 && ok "MariaDB is stopped" || ko "something still listens on 3306"; }
