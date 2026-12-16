#!/bin/bash
# A Samba AD DC for tests/test_2_2_ad_samba.py: realm LAB.TEST, LDAPS on 127.0.0.1:636 as dc1.lab.test.
# Debian or Ubuntu, as root: apt-get install -y samba-ad-dc ldb-tools, then: bash tests/samba/setup.sh /tmp/sambadc
# Then: ITF_TEST_SAMBA=/tmp/sambadc/dc/private/tls/ca.pem python -m pytest tests/test_2_2_ad_samba.py
set -e
ROOT="${1:-/tmp/sambadc}"
PY=$(head -1 /usr/bin/samba-tool | sed 's/^#!//; s/ .*//'); [ -x "$PY" ] || PY=python3
ST="$PY /usr/bin/samba-tool"
if [ ! -f "$ROOT/dc/etc/smb.conf" ]; then
  $ST domain provision --targetdir="$ROOT/dc" --realm=LAB.TEST --domain=LAB --server-role=dc --dns-backend=NONE --adminpass='Adm1n-Lab-Pass!' \
    --host-name=dc1 --option="interfaces=lo" --option="bind interfaces only=yes" >/dev/null
  sed -i '/\[global\]/a\        server services = ldap kdc\n        tls enabled = yes' "$ROOT/dc/etc/smb.conf"
fi
grep -q "dc1.lab.test" /etc/hosts || echo "127.0.0.1 dc1.lab.test dc1" >> /etc/hosts
pgrep -f "samba -i -M single -s $ROOT" >/dev/null || { nohup samba -i -M single -s "$ROOT/dc/etc/smb.conf" > "$ROOT/samba.log" 2>&1 & }
for i in $(seq 1 30); do (echo > /dev/tcp/127.0.0.1/636) 2>/dev/null && break; sleep 1; done
H="-H $ROOT/dc/private/sam.ldb -s $ROOT/dc/etc/smb.conf"
B="DC=lab,DC=test"
$ST domain passwordsettings set $H --complexity=on --min-pwd-length=12 --history-length=24 --min-pwd-age=0 --max-pwd-age=60 >/dev/null
for ou in "People" "Admin accounts" "Test accounts" "Service Accounts"; do $ST ou create "OU=$ou,$B" $H >/dev/null 2>&1 || true; done
mk() { $ST user create "$1" "$2" $H --userou="$3" --given-name="$4" --surname="$5" >/dev/null 2>&1 || true; }
mk bob.user 'Bob-Lab-Pass-2026!' "OU=People" Bob User
mk adm-bob.user 'AdmBob-Lab-Pass-2026!' "OU=Admin accounts" Bob Admin
mk adm-jerem 'AdmJerem-Lab-Pass-2026!' "OU=Admin accounts" Jerem Admin
mk test-nkp-01 'TestNkp-Lab-Pass-2026!' "OU=Test accounts" Test NKP
mk svc-backup-veeam 'Veeam-Lab-Pass-2026!' "OU=Service Accounts" Backup Veeam
mk svc-it-factory 'ItfRead-Lab-Pass-2026!' "OU=Service Accounts" IT Factory
mk svc-it-factory-reset 'ItfReset-Lab-Pass-2026!' "OU=Service Accounts" IT Factory-Reset
$ST group addmembers "Domain Admins" adm-jerem $H >/dev/null 2>&1 || true
SID=$($ST user show svc-it-factory-reset $H --attributes=objectSid | awk '/^objectSid/{print $2}')
for ou in "Test accounts" "Service Accounts"; do  # not "Admin accounts": the tests check it is refused there
  for ace in "(OA;CIIO;CR;00299570-246d-11d0-a768-00aa006e0529;bf967aba-0de6-11d0-a285-00aa003049e2;$SID)" \
             "(OA;CIIO;WP;bf967a0a-0de6-11d0-a285-00aa003049e2;bf967aba-0de6-11d0-a285-00aa003049e2;$SID)" \
             "(OA;CIIO;WP;28630ebf-41d5-11d1-a9c1-0000f80367c1;bf967aba-0de6-11d0-a285-00aa003049e2;$SID)"; do
    $ST dsacl set $H --objectdn="OU=$ou,$B" --sddl="$ace" >/dev/null
  done
done
echo "Samba AD ready: CA $ROOT/dc/private/tls/ca.pem"
