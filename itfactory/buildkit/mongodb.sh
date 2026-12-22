#: settings
DB=@DB@                         # MongoDB Community, for one server or a replica set
DBUSER=@DBUSER@; UNIT=mongod.service; UNITS="mongod.service mongos.service"; PORTS="27017 27018 27019"
STEPS="mongodb tools names"; TESTS="test test-ha"; NEED_GB=4; NEED_DISK=12
PROGRAMS="$SOFT/bin/mongod $SOFT/bin/mongos"
TOOLS=100.14.0; SHELL_=2.14.4   # the database tools, and mongosh
CNF=/etc/mongod.conf            # the settings of a first database, when this VM is a server to use now
SOURCES='
mongotools  https://github.com/mongodb/mongo-tools     100.14.0          d909d040daa15cc1356071e835e4bac31a96dce3
'
FILES='
mongodb.tgz  https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-@PLATFORM@-@DB@.tgz  @SHA@
mongosh.tgz  https://github.com/mongodb-js/mongosh/releases/download/v2.14.4/mongosh-2.14.4-linux-x64.tgz  1af802ab2bc0230487001d1920fd7ef36bce7088812958e24e84d2b42e36c81d
'
SITES="https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-@PLATFORM@-@DB@.tgz https://github.com/mongodb/mongo-tools/info/refs?service=git-upload-pack"
#: packages
#@ packages | The packages of @OS@ | Go, for the database tools, and the libraries MongoDB uses when it runs. On a golden image most are there already.
do_packages(){
  if [ "$SYSTEM" = ubuntu ]; then
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends golang-1.24-go git curl ca-certificates libcurl4t64 libssl3t64 liblzma5 libgssapi-krb5-2 numactl lvm2 xfsprogs sshpass iproute2
  else
    dnf install -y -q golang git curl ca-certificates libcurl openssl openssl-libs xz-libs krb5-libs numactl lvm2 xfsprogs iproute procps-ng util-linux tar gzip
    command -v sshpass >/dev/null || dnf install -y -q sshpass || { dnf install -y -q epel-release && dnf install -y -q sshpass; }
  fi
}
go_(){ local g=/usr/lib/go-1.24/bin/go; [ -x $g ] || g=go; GOFLAGS=-mod=vendor GOTOOLCHAIN=local CGO_ENABLED=0 GOCACHE=$SRC/gocache GOPATH=$SRC/go "$g" "$@"; }
ok_packages(){ is "Go" "go1.2" "$(go_ version)"; command -v sshpass >/dev/null && ok "sshpass, for the clones and restores of NDB"; }
cpu_ok(){ grep -qw avx /proc/cpuinfo && ok "the CPU has AVX" || { ko "the CPU of this VM has no AVX: MongoDB 5.0 and later do not start on it. Look at the CPU type of the VM"; }; }

#: steps
#@ mongodb | MongoDB @DB@ | The official release file for @OS@, compared with the SHA-256 its project publishes: mongod and mongos. It is not compiled here: that takes a compiler and tools of its own, fetched during the build, and hours.
do_mongodb(){
  getent group $DBUSER >/dev/null || groupadd -r $DBUSER; getent passwd $DBUSER >/dev/null || useradd -r -g $DBUSER -d /var/lib/mongo -s /sbin/nologin $DBUSER
  mkdir -p $SOFT/bin $SRC/m; tar -xzf $SRC/mongodb.tgz -C $SRC/m --strip-components=1
  install -m 755 $SRC/m/bin/mongod $SRC/m/bin/mongos $SOFT/bin/
  cp $SRC/m/LICENSE-Community.txt $SRC/m/THIRD-PARTY-NOTICES $SOFT/ 2>/dev/null || true
}
ok_mongodb(){ is mongod "v@DB@" "$($SOFT/bin/mongod --version)"; is mongos "v@DB@" "$($SOFT/bin/mongos --version)"; }

#@ tools | mongosh and the database tools | mongosh is its official release file. The tools (mongodump, mongorestore and the others) are compiled from their source, with the libraries it brings: NDB makes no profile when mongodump or mongorestore is missing.
do_tools(){
  mkdir -p $SRC/s; tar -xzf $SRC/mongosh.tgz -C $SRC/s --strip-components=1; install -m 755 $SRC/s/bin/mongosh $SOFT/bin/; install -m 644 $SRC/s/bin/mongosh_crypt_v1.so $SOFT/bin/
  cd $SRC/mongotools; local t; for t in bsondump mongodump mongorestore mongoexport mongoimport mongofiles mongostat mongotop; do go_ build -p "$JOBS" -ldflags "-s -w -X main.VersionStr=$TOOLS -X main.GitCommit=d909d040" -o $SOFT/bin/$t ./$t/main; done
}
ok_tools(){ is mongosh "$SHELL_" "$(HOME=$(mktemp -d) $SOFT/bin/mongosh --version)"; local t; for t in mongodump mongorestore bsondump; do is "$t" "$TOOLS" "$($SOFT/bin/$t --version)"; done; }

#@ names | The names NDB looks for | The user $DBUSER, the folders, and links in /usr/bin. The software home to give NDB is @HOME@: never /usr, because NDB mounts the software disk on that folder.
do_names(){
  install -d -o $DBUSER -g $DBUSER -m 750 /var/lib/mongo /var/log/mongodb
  local p; for p in $SOFT/bin/*; do [ -x "$p" ] && ln -sf "$p" "/usr/bin/$(basename "$p")"; done
  echo "export PATH=$SOFT/bin:\$PATH" > /etc/profile.d/$SET.sh
  printf '%s soft nofile 64000\n%s hard nofile 64000\n%s soft nproc 64000\n%s hard nproc 64000\n' $DBUSER $DBUSER $DBUSER $DBUSER > /etc/security/limits.d/90-$SET.conf
  echo 'vm.max_map_count = 262144' > /etc/sysctl.d/90-$SET.conf; sysctl -q -p /etc/sysctl.d/90-$SET.conf 2>/dev/null || true
}
ok_names(){
  local p; for p in mongod mongos mongosh mongodump mongorestore; do env -i PATH=/usr/sbin:/usr/bin sh -c "command -v $p" >/dev/null || ko "$p is not found in /usr/bin"; done; [ $FAILS != 0 ] || ok "mongod, mongos, mongosh, mongodump and mongorestore are found, and the user $DBUSER is there"
  ! command -v getenforce >/dev/null || [ "$(getenforce)" != Enforcing ] || warn "SELinux is enforcing: a MongoDB made by NDB may not start on it. Part 6 of the runbook says what to do"
}

#: test
try_up(){ # N PORT [OPTIONS]   a test server, stopped at the end of the test
  install -d -o $DBUSER -g $DBUSER -m 700 $TRY/db$1
  asdb mongod --dbpath $TRY/db$1 --port "$2" --bind_ip 127.0.0.1 --unixSocketPrefix $TRY --wiredTigerCacheSizeGB 0.25 --logpath $TRY/$1.log --pidfilepath $TRY/$1.pid "${@:3}" >/dev/null 2>&1 &
  local i; for i in $(seq 60); do js "$2" 'db.runCommand({ping:1}).ok' >/dev/null 2>&1 && return 0; sleep 1; done; tail -3 $TRY/$1.log; return 1
}
js(){ asdb env HOME=$TRY mongosh --quiet --norc "${3:-mongodb://127.0.0.1:$1/shop?directConnection=true}" --eval "$2"; }
try_down(){ js "$1" 'db.getSiblingDB("admin").shutdownServer({force:true})' >/dev/null 2>&1 || true; local i; for i in $(seq 60); do ! free "$1" || return 0; sleep 1; done; return 1; }

#@ test | Test: one MongoDB | A small database, made for the test and removed after it: TLS, a dump, and the same dump restored after the collection was dropped.
do_test(){
  test_off; rm -rf $TRY; install -d -o $DBUSER -g $DBUSER -m 700 $TRY; cd $TRY
  openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=127.0.0.1 -addext subjectAltName=IP:127.0.0.1 -keyout $TRY/k -out $TRY/ca.pem 2>/dev/null; cat $TRY/k $TRY/ca.pem > $TRY/tls.pem; chown $DBUSER: $TRY/*
  try_up 1 57017 --tlsMode preferTLS --tlsCertificateKeyFile $TRY/tls.pem --tlsCAFile $TRY/ca.pem --tlsAllowConnectionsWithoutCertificates
  is "server" "@DB@" "$(js 57017 'db.version()')"
  is "TLS" "TLS" "$(js 57017 'const s=db.serverStatus().transportSecurity; Object.entries(s).filter(([k,v])=>Number(v)>0).map(([k])=>"TLS "+k).join()' "mongodb://127.0.0.1:57017/shop?directConnection=true&tls=true&tlsCAFile=$TRY/ca.pem")"
  js 57017 'db.orders.insertMany([{_id:1,v:"one"},{_id:2,v:"two"},{_id:3,v:"three"}]); db.orders.createIndex({v:1})' >/dev/null
  asdb mongodump --quiet --port 57017 --db shop --archive=$TRY/dump.gz --gzip; js 57017 'db.orders.drop()' >/dev/null
  asdb mongorestore --quiet --port 57017 --archive=$TRY/dump.gz --gzip
  is "the dump restored, documents" 3 "$(js 57017 'db.orders.countDocuments()')"; try_down 57017
}
ok_test(){ free 57017 && ok "the test database is stopped" || ko "the test database still runs"; }

#@ test-ha | Test: a replica set | Three MongoDB servers on this VM for a minute, in one replica set. The primary is killed: another one must take the writes, with no document lost. NDB makes the real one; this only proves that the programs work together.
do_test-ha(){
  test_off; rm -rf $TRY; install -d -o $DBUSER -g $DBUSER -m 700 $TRY; cd $TRY
  local n i t0 u="mongodb://127.0.0.1:57011,127.0.0.1:57012,127.0.0.1:57013/shop?replicaSet=try&w=majority&serverSelectionTimeoutMS=60000"
  for n in 1 2 3; do try_up $n 5701$n --replSet try; done
  js 57011 'rs.initiate({_id:"try",settings:{electionTimeoutMillis:3000},members:[{_id:1,host:"127.0.0.1:57011",priority:2},{_id:2,host:"127.0.0.1:57012"},{_id:3,host:"127.0.0.1:57013"}]}).ok' >/dev/null
  for i in $(seq 60); do [ "$(js 57011 'rs.status().members.filter(m=>[1,2].includes(m.state)).length' 2>/dev/null)" != 3 ] || [ "$(js 57011 'db.hello().isWritablePrimary')" != true ] || break; sleep 1; done
  is "servers in the replica set" 3 "$(js 57011 'rs.status().members.filter(m=>[1,2].includes(m.state)).length')"
  js 0 'for (let i=1;i<=200;i++) db.t.insertOne({_id:i})' "$u" >/dev/null
  kill -9 "$(cat $TRY/1.pid)"; t0=$SECONDS; js 0 'db.t.insertOne({_id:1000})' "$u" >/dev/null
  is "the primary killed, a new one wrote after $((SECONDS-t0)) s: documents" 201 "$(js 0 'db.t.countDocuments()' "$u")"
  try_down 57012; try_down 57013
}
ok_test-ha(){ test_off; local p; for p in 57011 57012 57013; do free $p || ko "the test set still listens on $p"; done; [ $FAILS != 0 ] || ok "the test set is stopped"; }
test_off(){ pkill -9 -f "mongod --dbpath $TRY/" 2>/dev/null || true; }

#: server
#@ server | A server to use now | Only with FOR=server. A first database, started now and with the VM. It asks for a user and a password; part 6 of the runbook makes the first user, from this VM only.
do_server(){
  local d; d=$(data_at); test_off; install -d -o $DBUSER -g $DBUSER -m 750 "$d"; mongo_conf "$d"
  cat > /etc/systemd/system/$UNIT <<U
[Unit]
Description=MongoDB @DB@, $SET
After=network-online.target
Wants=network-online.target
RequiresMountsFor=$d
[Service]
User=$DBUSER
Group=$DBUSER
ExecStart=$SOFT/bin/mongod --config $CNF
LimitNOFILE=64000
LimitNPROC=64000
LimitMEMLOCK=infinity
TasksMax=infinity
Restart=on-failure
[Install]
WantedBy=multi-user.target
U
  systemctl daemon-reload; systemctl enable --now $UNIT; open_port 27017; local i; for i in $(seq 60); do ! free 27017 || { sleep 1; continue; }; break; done
}
mongo_conf(){ # DBPATH   the settings of a first database; the journal goes on the disks of the logs, if there are any
  if mountpoint -q $LOGS && [ ! -e "$1/journal" ]; then install -d -o $DBUSER -g $DBUSER -m 750 "$LOGS/$SET"; ln -s "$LOGS/$SET" "$1/journal"; chown -h $DBUSER: "$1/journal"; fi
  cat > $CNF <<C
storage:
  dbPath: $1
systemLog:
  destination: file
  path: /var/log/mongodb/mongod.log
  logAppend: true
net:
  port: 27017
  bindIp: 0.0.0.0
security:
  authorization: enabled
C
}
server_says(){ HOME=$(mktemp -d) mongosh --quiet --norc "mongodb://127.0.0.1:27017/?directConnection=true" --eval 'db.version()'; }

#: register
register_on(){
  local d p; d=$(data_at); install -d -o $DBUSER -g $DBUSER -m 750 "$d"; mongo_conf "$d"
  systemd-run -q --collect --unit=$SET-register -p User=$DBUSER -p LimitNOFILE=64000 $SOFT/bin/mongod --config $CNF
  for _ in $(seq 60); do server_says >/dev/null 2>&1 && break; sleep 1; done
  if [ ! -e "$STATE/admin" ]; then
    read -rsp "  A password for the database user admin: " p; echo; [[ "$p" =~ ^[A-Za-z0-9._-]{12,}$ ]] || { register_off; ko "12 characters at least: letters, digits, dot, dash and underscore"; return 1; }
    P="$p" HOME=$(mktemp -d) mongosh --quiet --norc "mongodb://127.0.0.1:27017/admin?directConnection=true" --eval 'db.createUser({user:"admin",pwd:process.env.P,roles:["root"]}).ok' >/dev/null && touch $STATE/admin
  fi
  ok "MongoDB runs on port 27017, its data in $d, its user admin. Software home for NDB: $SOFT. It does not start with the VM"
  say "  Once NDB has registered the VM: sudo bash $0 register-off"
}
register_off(){ systemctl stop $SET-register 2>/dev/null || true; free 27017 && ok "MongoDB is stopped" || ko "something still listens on 27017"; }
