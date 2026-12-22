#: settings
DB=@DB@                         # MySQL Community Server, with Group Replication and MySQL Router
DBUSER=mysql; UNIT=mysqld.service; UNITS="mysqld.service mysql.service mysqlrouter.service"; PORTS="3306 33060"
STEPS="mysql names"; TESTS="test test-ha"; NEED_GB=4; NEED_DISK=22
PROGRAMS="$SOFT/bin/mysqld $SOFT/bin/mysql $SOFT/bin/mysqlrouter"
CNF=/etc/$SET.cnf               # the settings of a first database, when this VM is a server to use now
SOURCES='
mysql       https://github.com/mysql/mysql-server      mysql-@DB@     @COMMIT@
'
FILES='
@BOOST@
'
SITES="https://github.com/mysql/mysql-server/info/refs?service=git-upload-pack @BOOST_SITE@"
#: packages
#@ packages | The packages of @OS@ | The compiler, the headers, and the libraries MySQL uses when it runs. On a golden image most are there already.
do_packages(){
  if [ "$SYSTEM" = ubuntu ]; then
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
      build-essential bison perl pkg-config cmake ninja-build git curl ca-certificates bzip2 \
      libssl-dev libncurses-dev libaio-dev libnuma-dev libsystemd-dev libtirpc-dev rpcsvc-proto lvm2 xfsprogs sshpass iproute2
  else
    dnf install -y -q dnf-plugins-core && dnf config-manager --set-enabled crb || warn "no repository named crb here: the -devel packages must come from your mirror"
    dnf install -y -q gcc gcc-c++ make bison perl pkgconf-pkg-config cmake ninja-build git curl ca-certificates bzip2 \
      openssl openssl-devel ncurses-devel libaio-devel numactl-devel systemd-devel libtirpc-devel rpcgen lvm2 xfsprogs iproute procps-ng util-linux
    command -v sshpass >/dev/null || dnf install -y -q sshpass || { dnf install -y -q epel-release && dnf install -y -q sshpass; }
    # MySQL is compiled with this compiler on version 9, by its own project too; version 10 has a newer one already
    [ "$(. /etc/os-release; echo "${VERSION_ID%%.*}")" != 9 ] || dnf install -y -q gcc-toolset-12-gcc gcc-toolset-12-gcc-c++ gcc-toolset-12-binutils gcc-toolset-12-annobin-annocheck gcc-toolset-12-annobin-plugin-gcc
  fi
}
ok_packages(){ ok "gcc $(gcc -dumpfullversion), $(. /etc/os-release; echo "$PRETTY_NAME")"; command -v sshpass >/dev/null && ok "sshpass, for the clones and restores of NDB"; }
cpu_ok(){ return 0; }

#: steps
#@ mysql | MySQL @DB@ | Built from its source with the TLS library of the system, systemd, NUMA, the plugins of high availability (Group Replication and Clone) and MySQL Router, which comes from the same source. It takes most of the time of the build.
do_mysql(){
  getent group mysql >/dev/null || groupadd -r mysql; getent passwd mysql >/dev/null || useradd -r -g mysql -d /var/lib/mysql -s /sbin/nologin mysql
  rm -rf $SRC/build && mkdir -p $SRC/build $SRC/boost
  local boost=""; for boost in $SRC/boost_*.tar.bz2; do [ ! -f "$boost" ] || tar -xjf "$boost" -C $SRC/boost; done
  cmake -S $SRC/mysql -B $SRC/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=$SOFT -DSYSCONFDIR=/etc \
    -DMYSQL_DATADIR=/var/lib/mysql -DMYSQL_UNIX_ADDR=/var/lib/mysql/mysql.sock -DSYSTEMD_PID_DIR=/run/mysqld -DWITH_BOOST=$SRC/boost \
    -DWITH_SSL=system -DWITH_SYSTEMD=ON -DWITH_NUMA=ON -DWITH_ROUTER=ON -DWITH_NDBCLUSTER_STORAGE_ENGINE=OFF -DWITH_UNIT_TESTS=OFF -DWITH_AUTHENTICATION_CLIENT_PLUGINS=OFF -DINSTALL_MYSQLTESTDIR=
  ninja -C $SRC/build -j "$JOBS"
  ninja -C $SRC/build install
  rm -rf $SOFT/mysql-test
}
ok_mysql(){
  is MySQL "@DB@" "$($SOFT/bin/mysqld --version)"; is "MySQL Router" "@DB@" "$($SOFT/bin/mysqlrouter --version)"
  local p; for p in group_replication mysql_clone auth_socket; do [ -f $SOFT/lib/plugin/$p.so ] && ok "the plugin $p" || ko "the plugin $p is missing"; done
}

#@ names | The names NDB looks for | The user mysql, the folders of the data and of the socket, and links in /usr/bin and /usr/sbin.
do_names(){
  install -d -o mysql -g mysql -m 755 /var/lib/mysql; echo 'd /run/mysqld 0755 mysql mysql -' > /etc/tmpfiles.d/mysqld.conf; install -d -o mysql -g mysql -m 755 /run/mysqld
  local p; for p in mysqld mysql mysqladmin mysqldump mysqlbinlog mysqlcheck mysql_config mysql_config_editor mysqlrouter mysqlrouter_passwd; do ln -sf $SOFT/bin/$p /usr/bin/$p; done; ln -sf $SOFT/bin/mysqld /usr/sbin/mysqld
  echo "export PATH=$SOFT/bin:\$PATH" > /etc/profile.d/$SET.sh
  echo "$SOFT/lib" > /etc/ld.so.conf.d/$SET.conf && ldconfig
}
ok_names(){ local p; for p in mysqld mysql mysqladmin mysqldump mysqlbinlog mysqlrouter; do env -i PATH=/usr/sbin:/usr/bin sh -c "command -v $p" >/dev/null || ko "$p is not found in /usr/bin or /usr/sbin"; done; [ $FAILS != 0 ] || ok "mysqld, mysql, mysqldump, mysqlbinlog and mysqlrouter are found, and the user mysql is there"; }

#: test
try_up(){ # N PORT   a test server, stopped at the end of the test
  asdb mysqld --no-defaults --datadir=$TRY/db$1 --port="$2" --bind-address=127.0.0.1 --socket=$TRY/$1.sock --mysqlx=OFF --pid-file=$TRY/$1.pid --log-error=$TRY/$1.log --server-id="$1" --log-bin=bin --gtid-mode=ON \
    --enforce-gtid-consistency=ON --innodb-buffer-pool-size=128M --plugin-load-add=group_replication.so --plugin-load-add=mysql_clone.so --report-host=127.0.0.1 "${@:3}" >/dev/null 2>&1 &
  local i; for i in $(seq 90); do asdb mysqladmin --no-defaults --socket=$TRY/$1.sock -u root ping >/dev/null 2>&1 && return 0; sleep 1; done; tail -5 $TRY/$1.log; return 1
}
sql(){ asdb mysql --no-defaults --socket=$TRY/$1.sock -u root -BN -e "$2"; }
try_down(){ asdb mysqladmin --no-defaults --socket=$TRY/$1.sock -u root shutdown >/dev/null 2>&1; local i; for i in $(seq 60); do [ -e $TRY/$1.pid ] || return 0; sleep 1; done; return 1; }

#@ test | Test: one MySQL | A small database, made for the test and removed after it: TLS, a dump, the logs played again to a point in time, and a clone of the whole server into another folder.
do_test(){
  test_off; rm -rf $TRY; install -d -o mysql -g mysql -m 700 $TRY; cd $TRY
  asdb mysqld --no-defaults --initialize-insecure --datadir=$TRY/db1 --log-error=$TRY/init.log; try_up 1 53306
  is "server" "@DB@" "$(sql 1 'select version()')"
  sql 1 "create user t@'127.0.0.1' identified by 'Try-Only-1' require ssl; grant all on *.* to t@'127.0.0.1'; create database shop; create table shop.orders(id int primary key, v varchar(20)) engine=innodb; insert into shop.orders values (1,'one'),(2,'two')"
  is "TLS" "TLSv1" "$(asdb mysql --no-defaults -h 127.0.0.1 -P 53306 -u t --password=Try-Only-1 --ssl-mode=REQUIRED -BN -e "show status like 'Ssl_version'" 2>/dev/null)"
  asdb bash -c "mysqldump --no-defaults --socket=$TRY/1.sock -u root --single-transaction --set-gtid-purged=OFF --source-data=2 --databases shop > $TRY/dump.sql"
  sql 1 "insert into shop.orders values (3,'three')"; local file pos; read -r file pos <<< "$(sed -n "s/^-- CHANGE .*_LOG_FILE='\([^']*\)', .*_LOG_POS=\([0-9]*\);/\1 \2/p" $TRY/dump.sql)"
  local stop; stop=$(sql 1 "@STATUS@" | cut -f2); sql 1 "drop table shop.orders"
  asdb bash -c "mysql --no-defaults --socket=$TRY/1.sock -u root < $TRY/dump.sql; mysqlbinlog --no-defaults --skip-gtids --start-position=$pos --stop-position=$stop $TRY/db1/$file | mysql --no-defaults --socket=$TRY/1.sock -u root"
  is "the dump, then the logs up to the moment before the table was dropped, rows" 3 "$(sql 1 'select count(*) from shop.orders')"
  sql 1 "clone local data directory '$TRY/copy'"; try_down 1; mv $TRY/copy $TRY/db2; try_up 2 53306
  is "the clone, rows" 3 "$(sql 2 'select count(*) from shop.orders')"; try_down 2
}
ok_test(){ free 53306 && ok "the test database is stopped" || ko "the test database still runs"; }

#@ test-ha | Test: high availability | Three MySQL servers on this VM for a minute, in one group. The primary is killed: another one must take the writes, with no row lost. NDB makes the real cluster; this only proves that the programs work together.
do_test-ha(){
  test_off; rm -rf $TRY; install -d -o mysql -g mysql -m 700 $TRY; cd $TRY
  local n i t0 s="127.0.0.1:53311,127.0.0.1:53312,127.0.0.1:53313"
  for n in 1 2 3; do
    asdb mysqld --no-defaults --initialize-insecure --datadir=$TRY/db$n --log-error=$TRY/init$n.log
    try_up $n 5330$n --loose-group-replication-group-name=aaaaaaaa-1111-4222-8333-bbbbbbbbbbbb --loose-group-replication-start-on-boot=OFF --loose-group-replication-local-address=127.0.0.1:5331$n \
      --loose-group-replication-group-seeds=$s --loose-group-replication-recovery-get-public-key=ON --loose-group-replication-member-expel-timeout=2 --innodb-flush-log-at-trx-commit=1
    sql $n "set sql_log_bin=0; create user repl@'%' identified by 'Try-Only-1'; grant replication slave, backup_admin, group_replication_stream on *.* to repl@'%'; set sql_log_bin=1; @RECOVERY@ for channel 'group_replication_recovery'"
  done
  sql 1 "set global group_replication_bootstrap_group=ON; start group_replication; set global group_replication_bootstrap_group=OFF; create database shop; create table shop.t(id int primary key)"
  sql 2 "start group_replication"; sql 3 "start group_replication"
  for i in $(seq 60); do [ "$(sql 1 "select count(*) from performance_schema.replication_group_members where member_state='ONLINE'")" != 3 ] || break; sleep 1; done
  is "servers in the group" 3 "$(sql 1 "select count(*) from performance_schema.replication_group_members where member_state='ONLINE'")"
  for i in $(seq 200); do echo "insert into shop.t values ($i);"; done | asdb mysql --no-defaults --socket=$TRY/1.sock -u root
  kill -9 "$(cat $TRY/1.pid)"; t0=$SECONDS
  for i in $(seq 90); do for n in 2 3; do ! sql $n "insert into shop.t values (1000)" 2>/dev/null || break 2; done; sleep 1; done
  is "the primary killed, a new one wrote after $((SECONDS-t0)) s: rows on server $n" 201 "$(sql $n 'select count(*) from shop.t')"
  try_down 3; try_down 2
}
ok_test-ha(){ test_off; local p; for p in 53301 53302 53303 53311 53312 53313; do free $p || ko "the test group still listens on $p"; done; [ $FAILS != 0 ] || ok "the test group is stopped"; }
test_off(){ pkill -9 -f "^mysqld .*$TRY/" 2>/dev/null || true; pkill -9 -f "mysqld --no-defaults --datadir=$TRY/" 2>/dev/null || true; }

#: server
#@ server | A server to use now | Only with FOR=server. A first database, started now and with the VM. The database user root has no password: it answers to root of the VM only. Everybody else signs in with a password.
do_server(){
  local d; d=$(data_at); test_off
  if [ ! -d "$d/mysql" ]; then
    install -d -o mysql -g mysql -m 750 "$d"; mysql_conf "$d"
    asdb mysqld --defaults-file=$CNF --initialize-insecure
    asdb mysqld --defaults-file=$CNF --skip-networking --plugin-load-add=auth_socket.so --daemonize
    asdb mysql --defaults-file=$CNF -u root -e "install plugin auth_socket soname 'auth_socket.so'; alter user root@localhost identified with auth_socket" 2>/dev/null || asdb mysql --defaults-file=$CNF -u root -e "alter user root@localhost identified with auth_socket"
    kill "$(cat /run/mysqld/mysqld.pid)"; while [ -e /run/mysqld/mysqld.pid ]; do sleep 1; done
  fi
  cat > /etc/systemd/system/$UNIT <<U
[Unit]
Description=MySQL @DB@, $SET
After=network-online.target
Wants=network-online.target
RequiresMountsFor=$d
[Service]
Type=notify
User=mysql
Group=mysql
RuntimeDirectory=mysqld
RuntimeDirectoryPreserve=yes
ExecStart=$SOFT/bin/mysqld --defaults-file=$CNF
Environment=MYSQLD_PARENT_PID=1
LimitNOFILE=65535
Restart=on-failure
RestartPreventExitStatus=1
TimeoutSec=0
[Install]
WantedBy=multi-user.target
U
  systemctl daemon-reload; systemctl enable --now $UNIT; open_port 3306
}
mysql_conf(){ # DATADIR   the settings of a first database: its memory from the memory of the VM
  local logs="$1"; ! mountpoint -q $LOGS || { logs=$LOGS/$SET; install -d -o mysql -g mysql -m 750 "$logs"; }
  cat > $CNF <<C
[mysqld]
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
server_says(){ mysql --defaults-file=$CNF -u root -BN -e 'select version()'; }

#: register
register_on(){
  local d p; d=$(data_at)
  if [ ! -d "$d/mysql" ]; then
    read -rsp "  A password for the database user root: " p; echo; [[ "$p" =~ ^[A-Za-z0-9._-]{12,}$ ]] || { ko "12 characters at least: letters, digits, dot, dash and underscore"; return 1; }
    install -d -o mysql -g mysql -m 750 "$d"; mysql_conf "$d"; printf "alter user root@localhost identified by '%s';\n" "$p" > /run/mysqld/first.sql; chown mysql: /run/mysqld/first.sql; chmod 600 /run/mysqld/first.sql
    asdb mysqld --defaults-file=$CNF --initialize-insecure; asdb mysqld --defaults-file=$CNF --init-file=/run/mysqld/first.sql --daemonize; rm -f /run/mysqld/first.sql
  else asdb mysqld --defaults-file=$CNF --daemonize; fi
  ok "MySQL runs on port 3306, its data in $d. Software home for NDB: $SOFT. It does not start with the VM"
  say "  Once NDB has registered the VM: sudo bash $0 register-off"
}
register_off(){ [ ! -f /run/mysqld/mysqld.pid ] || { kill "$(cat /run/mysqld/mysqld.pid)"; while [ -e /run/mysqld/mysqld.pid ]; do sleep 1; done; }; free 3306 && ok "MySQL is stopped" || ko "something still listens on 3306"; }
