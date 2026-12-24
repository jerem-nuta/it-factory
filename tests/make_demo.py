"""The data of the demo: sample lab data put in through the real API, then every page's answers recorded.

Not a test of the suite (its name does not start with test_). Run it on purpose, with the test database:
    python -m pytest -q -p no:cacheprovider tests/make_demo.py
It writes itfactory/demo/admin.json, user.json and maint.json: what IT Factory answers to an admin (Alice), to a user
(Bob) and, from 2.3, to a maintenance admin (the emergency account), for every address the pages read. The demo (Open the demo, in the menu) replays them in the browser: the
real interface, sample data, nothing saved. `npm run build` also puts them in samples/it-factory-demo.html, the demo
that opens with no server. Only sample data goes in: no real name, address or secret.
"""

import datetime as dt
import json
import pathlib
import urllib.parse
import uuid

from conftest import DIR, Browser, sql
from sqlalchemy import select
from sqlalchemy import text as sql_text
import test_2_2_cluster_deploy as cd
from test_2_2_free_subnets import FakePrism

from itfactory import cleanask, config, db, deploycl, flows, osname, prismnet, tasks, vmlists, web, ztf
from itfactory.tables import Task, new_id

OUT = pathlib.Path(__file__).resolve().parents[1] / "itfactory" / "demo"
RIGHTS = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}


def ok(r):
    assert r.status_code < 300, (r.request.method, r.request.url, r.status_code, r.text[:300])
    return r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text


def seed(admin: Browser, user: Browser, carol: Browser) -> dict:
    """A small lab: two Nutanix clusters, a Prism Central, switches, subnets, servers, accounts, and the work around them."""
    a = lambda m, u, body=None: ok(admin.request(m, u, json=body))  # noqa: E731
    ok(admin.put("/api/rights", json={"map": RIGHTS}))
    comp = lambda body: a("POST", "/api/components", {"fqdns": [], "ips": [], "needs": [], "used": [], **body})["id"]  # noqa: E731
    sa = comp({"name": "tor-a", "kind": "Switch", "ips": ["10.68.40.2"]})
    sb = comp({"name": "tor-b", "kind": "Switch", "ips": ["10.68.40.3"]})
    core = comp({"name": "Core network", "kind": "Network", "all": "stop"})
    dns = comp({"name": "DNS", "kind": "DNS service", "fqdns": ["dc01.emeagso2026.local"], "ips": ["10.68.40.11"], "needs": [{"id": core, "k": "stop"}]})
    comp({"name": "gitlab", "kind": "Application", "fqdns": ["gitlab.emeagso2026.local"], "ips": ["10.68.40.20"], "needs": [{"id": dns, "k": "stop"}],
          "access": [{"kind": "web", "label": "GitLab", "host": "gitlab.emeagso2026.local"}, {"kind": "ssh", "label": "Git over SSH", "host": "gitlab.emeagso2026.local", "extra": "git"}]})
    comp({"name": "harbor", "kind": "Container registry", "fqdns": ["harbor.emeagso2026.local"], "ips": ["10.68.40.21"], "needs": [{"id": dns, "k": "stop"}],
          "access": [{"kind": "web", "label": "Harbor", "host": "harbor.emeagso2026.local"}]})
    sid = a("POST", "/api/subnets", {"name": "Management", "cidr": "10.68.40.0/24", "gw": "10.68.40.1", "vlan": "40", "envs": ["Production"],
                                     "ranges": [{"type": "reserved", "from": "10.68.40.2", "to": "10.68.40.9", "note": "Switches"}, {"type": "dhcp", "from": "10.68.40.200", "to": "10.68.40.250"}]})["id"]
    a("POST", "/api/subnets", {"name": "Storage", "cidr": "10.68.41.0/24", "gw": "10.68.41.1", "vlan": "41", "envs": ["Production"], "ranges": []})
    a("POST", "/api/subnets", {"name": "Lab VMs", "cidr": "10.68.50.0/24", "gw": "10.68.50.1", "vlan": "50", "envs": ["Lab"], "ranges": []})
    for ip, f, fn in [("10.68.40.11", "dc01.emeagso2026.local", "Domain controller"), ("10.68.40.20", "gitlab.emeagso2026.local", "Source code"),
                      ("10.68.40.21", "harbor.emeagso2026.local", "Container registry")]:
        a("PUT", f"/api/subnets/{sid}/ips", {"ip": ip, "fqdn": f, "fn": fn})
    for f, ip, env in [("dc01.emeagso2026.local", "10.68.40.11", "Production"), ("gitlab.emeagso2026.local", "10.68.40.20", "Production"),
                       ("harbor.emeagso2026.local", "10.68.40.21", "Production"), ("pve.emeagso2026.local", "10.68.50.60", "Lab")]:
        a("POST", "/api/servers", {"f": f, "ip": ip, "env": env, "cats": []})
    st = admin.state()
    srv = {x["f"]: x["id"] for x in st["servers"]}
    acc = lambda body: a("POST", "/api/accounts", body)["id"]  # noqa: E731
    acc({"name": "svc-gitlab-runner", "desc": "Registers the CI runners", "passwords": {"": "Demo-Runner-Passw0rd-1"}, "srv": [srv["gitlab.emeagso2026.local"]]})
    acc({"name": "root", "use": "Container registry harbor", "desc": "Local root of the registry VM", "passwords": {"": "Demo-Harbor-Passw0rd-2"}, "srv": [srv["harbor.emeagso2026.local"]]})
    backup = acc({"name": "svc-backup", "desc": "Nightly backups of the databases", "passwords": {"": "Demo-Backup-Passw0rd-3"}, "srv": [srv["dc01.emeagso2026.local"]],
                  "approval": {"by": "", "max": 4}})
    prism_ro = acc({"name": "svc-prism-ro", "desc": "Viewer in Prism Central", "passwords": {"": "Demo-Viewer-Passw0rd-4"}})
    prism_net = acc({"name": "svc-prism-net", "desc": "Creates the subnets in Prism Central (Network Infra Admin)", "passwords": {"": "Demo-Net-Passw0rd-5"}})
    for use, desc, pw, ip in (("AWX", "Local administrator of AWX", "Demo-Awx-Passw0rd-7", ""), ("Prism Central pc-workload1", "Local administrator, for emergencies", "Demo-Pc1-Passw0rd-8", "10.68.40.100"),
                              ("Prism Central pc-workload2", "Local administrator, for emergencies", "Demo-Pc2-Passw0rd-9", "10.68.40.101")):  # 2.6h
        name = use.split()[-1].lower() + ".emeagso2026.local"
        at = [a("POST", "/api/servers", {"f": name, "ip": ip, "env": "Production", "cats": []})["id"]] if ip else []
        acc({"name": "admin", "use": use, "desc": desc, "passwords": {"": pw}, "srv": at, "restricted": True})
    acc({"name": "svc-vcenter-net", "desc": "Creates the port groups in vCenter (IT operations)", "passwords": {"": "Demo-Net-Passw0rd-6"}})  # 2.5d

    def cluster(name, base, env):
        return a("POST", "/api/clusters", {
            "platform": "nutanix", "name": name, "kind": "AHV cluster", "domain": "emeagso2026.local", "env": env, "need": 2, "deps": [dns], "take": True,
            "ips": [{"role": "Cluster virtual IP", "ip": f"10.68.40.{base}"}],
            "access": [{"kind": "web", "label": "Prism Element", "host": f"{name}.emeagso2026.local", "port": 9440, "user": "admin"}],
            "nodes": [{"name": f"{name}-n{i + 1}", "kind": "Node", "ips": [{"role": "AHV host", "ip": f"10.68.40.{base + 1 + i}"}, {"role": "IPMI", "ip": f"10.68.42.{base + 1 + i}"}],
                       "access": [{"kind": "ssh", "host": f"{name}-n{i + 1}.emeagso2026.local", "extra": "root"}],
                       "net": [{"name": "vs0", "use": "Management and CVM", "bond": "br0-up", "mode": "active-backup", "stop": True,
                                "nics": [{"nic": "eth0", "sw": sa, "port": f"Ethernet1/{base - 80 + i}"}, {"nic": "eth1", "sw": sb, "port": f"Ethernet1/{base - 80 + i}"}]}]}
                      for i in range(3)],
            "ctls": [{"name": f"{name}-cvm{i + 1}", "kind": "CVM", "on": i, "ips": [{"role": "CVM", "ip": f"10.68.40.{base + 4 + i}"}],
                      "access": [{"kind": "ssh", "host": f"{name}-cvm{i + 1}.emeagso2026.local", "extra": "nutanix"}]} for i in range(3)],
            "servers": [name], "cats": []})
    cluster("anna", 110, "Production")
    cluster("vortigern", 120, "Lab")
    comp({"name": "pc-workload1", "kind": "Prism Central", "fqdns": ["pc-workload1.emeagso2026.local"], "ips": ["10.68.40.100"], "needs": [{"id": dns, "k": "stop"}],
          "access": [{"kind": "web", "label": "Prism Central", "host": "pc-workload1.emeagso2026.local", "port": 9440, "user": "admin"}]})
    comp({"name": "pc-workload2", "kind": "Prism Central", "fqdns": ["pc-workload2.emeagso2026.local"], "ips": ["10.68.40.101"], "needs": [{"id": dns, "k": "stop"}]})
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    for name, vers, upd in [("anna", [["AOS", "7.0.1"], ["NCC", "5.1.0"]], {"AOS": "7.3"}), ("vortigern", [["AOS", "7.3"], ["NCC", "5.2.0"]], {}),
                            ("pc-workload1", [["Prism Central", "pc.7.6.0.10"], ["NCC", "5.2.0"]], {})]:
        meta = {"vers": [{"product": p, "version": v} for p, v in vers], "vsrc": {p: now for p, _ in vers}, "upd": upd}
        if name == "pc-workload1":
            meta["prism"] = {"url": "https://pc-workload1.emeagso2026.local:9440", "acc": prism_ro, "env": "", "on": True, "at": now, "seen": "2 clusters, 6 nodes, 14 LCM items",
                             "lists": [{"k": k, "w": w, "n": n, "of": n, "at": now} for k, w, n in READ_LISTS]}  # 2.5d
        sql("UPDATE element SET meta = coalesce(meta, '{}'::jsonb) || CAST(:m AS jsonb) WHERE name = :n", m=json.dumps(meta), n=name)
    # 2.2: each Prism Central in its region, each cluster under its Prism Central: Ask for a subnet picks a region, then its clusters
    pcs = {e["name"]: e["id"] for e in admin.state()["elements"] if e["kind"] == "Prism Central"}
    for name, meta in [("pc-workload1", {"region": "Paris · DC1"}), ("pc-workload2", {"region": "Paris · DC2", "prism": {"url": "https://pc-workload2.emeagso2026.local:9440"}}), ("anna", {"pc": pcs["pc-workload1"]}),
                       ("vortigern", {"pc": pcs["pc-workload2"]})]:
        sql("UPDATE element SET meta = coalesce(meta, '{}'::jsonb) || CAST(:m AS jsonb) WHERE name = :n", m=json.dumps(meta), n=name)
    today = dt.date.today()
    a("POST", "/api/projects", {"title": "Renew the Harbor certificate", "why": "It ends on 20 December",
                                "objective": "Replace the Harbor certificate before it ends, without stopping the image pulls.", "start": str(today), "due": str(today + dt.timedelta(days=8)), "links": []})
    team = a("POST", "/api/teams", {"name": "Network team", "groups": [f"{DIR}|Network"]})["id"]
    a("POST", "/api/teams", {"name": "Platform team", "groups": [f"{DIR}|Admins"]})
    st = admin.state()
    ids = {e["name"]: e["id"] for e in st["elements"]}
    opts = st["book"]["opts"]
    a("PUT", "/api/booking-settings", {"clusters": {ids["anna"]: {"on": True, "note": "3 nodes, 96 cores, 1.5 TB"}, ids["vortigern"]: {"on": True, "note": "3 nodes, for tests"}},
                                       "maxDays": 30, "opts": opts})
    a("PUT", "/api/signin-rules", {"mfa": "choose", "idle": 15, "pause": 30})
    for x in ({"name": "ext-routed", "cidr": "172.16.100.0/24", "vlan": "100", "nat": False}, {"name": "ext-nat", "cidr": "192.168.50.0/24", "vlan": "60", "nat": True}):
        a("POST", "/api/vpc-externals", x)
    ext = {x["name"]: x["id"] for x in admin.state()["vpc"]["externals"]}
    a("POST", "/api/vpcs", {"name": "prod-vpc", "plat": "nutanix", "mode": "nat", "ext": ext["ext-nat"], "t0": "", "subnets": [{"name": "app", "cidr": "10.0.2.0/24", "gw": "10.0.2.1"}],
                            "fips": [{"ext": "192.168.50.10", "int": "10.0.2.10", "vm": "web01"}], "bgp": {"asn": "65010", "gws": [], "peers": []}})
    ok(admin.post("/api/licences", data={"data": json.dumps({"contact": {"name": "Anne Reseller", "company": "Reseller SA", "email": "anne@reseller.example", "phone": "+33 5 56 00 00 01"},
                                                             "prod": "w22std", "serial": "QX7KD-2W9MB-HT4RC-PL3VN-XK3P8", "end": str(today + dt.timedelta(days=60))})}))
    fields = [{"id": "env", "kind": "list", "label": "Environment", "src": "ado", "data": "envs", "req": True},
              {"id": "name", "kind": "text", "label": "Name", "req": True, "pattern": "^[a-z0-9-]{3,30}$", "help": "Small letters, digits and dashes."},
              {"id": "ip", "kind": "text", "label": "Address", "req": True},
              {"id": "why", "kind": "long", "label": "Why", "req": True, "min": 10}]
    fid = a("POST", "/api/demand-forms", {"name": "DNS record", "cat": "Network", "descr": "An A record and its PTR, in the lab DNS.", "icon": "dns", "approve": True,
                                          "team": team, "time": "1 working day", "who": {"mode": "all", "teams": []}, "fields": fields})["id"]
    a("POST", f"/api/demand-forms/{fid}/publish")
    fw = a("POST", "/api/demand-forms", {"name": "Firewall opening", "cat": "Security", "descr": "Open a port between two zones.", "icon": "fw", "approve": True, "team": team,
                                         "time": "2 working days", "who": {"mode": "all", "teams": []},
                                         "fields": [{"id": "src", "kind": "text", "label": "From", "req": True}, {"id": "dst", "kind": "text", "label": "To", "req": True},
                                                    {"id": "port", "kind": "number", "label": "Port", "min": 1, "max": 65535, "req": True}, {"id": "why", "kind": "long", "label": "Why", "req": True}]})["id"]
    a("POST", f"/api/demand-forms/{fw}/publish")
    # the user asks; the manager answers
    u = lambda m, url, body=None: ok(user.request(m, url, json=body))  # noqa: E731
    u("POST", "/api/asks", {"account": backup, "why": "Restore test of the HR database", "hours": 1})
    u("POST", "/api/bookings", {"cl": [ids["vortigern"]], "start": str(today + dt.timedelta(days=3)), "end": str(today + dt.timedelta(days=7)), "what": opts[0], "size": "whole",
                                "net": "vlan", "netText": "VLAN 50", "rep": False, "after": "clean", "why": "NKP upgrade tests before the production change."})
    d1 = u("POST", "/api/demands", {"form": fid, "answers": {"env": "Lab", "name": "nkp-tests", "ip": "10.68.50.70", "why": "The NKP tests of next week need a name."}})["id"]
    # 2.2, Ask for a subnet: free subnets, two of them stretched; Bob asks for a stretched one, the manager approves, the team gives it
    free = []
    for name, cidr, gw, vlan, els in [("free-612", "10.68.66.0/26", "10.68.66.1", "612", []), ("free-620", "10.68.67.0/24", "10.68.67.1", "620", []),
                                      ("free-640", "10.68.70.0/27", "10.68.70.1", "640", [ids["anna"]])]:
        free.append(a("POST", "/api/subnets", {"name": name, "cidr": cidr, "gw": gw, "vlan": vlan, "envs": ["Production"], "els": els, "ranges": []})["id"])
    for x in free[:2]:
        a("PUT", f"/api/subnets/{x}/stretch", {"on": True, "how": "fvn", "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}, {"region": "Paris · DC2", "cls": [ids["vortigern"]]}]})
    a("PUT", "/api/free-subnets", {"ids": free, "free": True})
    a("PUT", "/api/subnet-ask", {"on": True, "approve": True, "team": team, "time": "2 working days", "prismAcc": prism_net, "dns": ["10.68.40.11"], "domain": "emeagso2026.local"})
    d2 = u("POST", "/api/subnet-requests", {"env": "Production", "st": True, "ip": "pool", "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}, {"region": "Paris · DC2", "cls": [ids["vortigern"]]}],
                                            "answers": {"what": "Billing, front end", "n": 40, "why": "The billing front end must keep running if one site stops.",
                                                        "fw": [{"to": "dc01.emeagso2026.local", "port": 636, "proto": "TCP"}]}})["id"]
    ok(carol.post(f"/api/demands/{d2}/approve", json={}))
    # One already given and created in Prism on anna, through a stand-in Prism Central (nothing leaves the test)
    d3 = u("POST", "/api/subnet-requests", {"env": "Production", "st": False, "ip": "pool", "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}],
                                            "answers": {"what": "Reports, batch", "n": 12, "why": "The nightly report jobs need their own subnet."}})["id"]
    ok(carol.post(f"/api/demands/{d3}/approve", json={}))
    ok(carol.post(f"/api/demands/{d3}/subnet", json={"subnet": free[2], "name": "reports-batch", "owner": "asker", "byHand": False, "prism": [ids["anna"]]}))
    u("POST", "/api/demands", {"form": fw, "answers": {"src": "Lab VMs", "dst": "harbor.emeagso2026.local", "port": 443, "why": "Pull images from Harbor during the NKP tests."}})
    ok(carol.post(f"/api/demands/{d1}/approve", json={}))
    a("PUT", "/api/syslog", {"on": True, "host": "siem.emeagso2026.local", "port": 6514, "proto": "tls", "fac": "local4", "what": "all"})
    # 2.2, Cluster booking with deployment: two clusters to deploy; Bob's deployed through a stand-in Foundation VM, Carol's to deploy
    build = a("POST", "/api/subnets", {"name": "build-210", "cidr": "10.210.0.0/24", "gw": "10.210.0.1", "vlan": "210", "envs": ["Lab"], "ranges": []})["id"]
    a("POST", "/api/subnets", {"name": "ipmi-61", "cidr": "10.68.61.0/24", "gw": "10.68.61.1", "vlan": "61", "envs": ["Lab"], "ranges": []})
    ipmi = acc({"name": "ipmi-bk-paris", "desc": "IPMI of the blocks people book", "passwords": {"": cd.IPMI_PW}})
    fc = acc({"name": "svc-prism-rw", "desc": "Foundation Central on pc-workload1", "passwords": {"": cd.FC_PW}})
    a("PUT", "/api/deploy-settings", {"fvm": "http://foundation01.emeagso2026.local:8000", "fc": pcs["pc-workload1"], "fcAcc": fc, "img": "https://naboo.emeagso2026.local/nutanix/"})
    common = {"where": "Paris · DC1", "aos": "7.3", "ahv": "10.3", "aosFile": cd.AOS, "ahvFile": cd.AHV, "subnet": build, "ipmiUser": "ADMIN", "ipmiMode": "same", "ipmiAcc": ipmi,
              "adm": "gen", "pc": pcs["pc-workload1"], "dns": ["10.68.40.11", "10.68.40.12"], "ntp": ["10.68.40.11"], "domain": "emeagso2026.local"}
    k1 = a("POST", "/api/cluster-defs", {**common, "name": "bk-paris-01", "model": "NX-3060-G8", "n": 3, "meth": "fnd", "serial": cd.SERIAL, "host0": "10.210.0.41",
                                         "cvm0": "10.210.0.45", "ipmi0": "10.68.61.61", "vip": "10.210.0.52", "dsip": "10.210.0.53"})["id"]
    k2 = a("POST", "/api/cluster-defs", {**common, "name": "bk-paris-02", "model": "NX-1065-G9", "n": 4, "meth": "fc", "serial": "24SM7D110021", "host0": "10.210.0.141",
                                         "cvm0": "10.210.0.145", "ipmi0": "10.68.61.161", "vip": "10.210.0.152", "dsip": "10.210.0.153"})["id"]
    why = "NKP 2.16 with three workers, for the data team's Kafka tests."
    b1 = u("POST", "/api/bookings", {"cl": [k1], "start": str(today), "end": str(today + dt.timedelta(days=6)), "what": opts[0], "why": why})["id"]
    ok(carol.post("/api/bookings", json={"cl": [k2], "start": str(today + dt.timedelta(days=3)), "end": str(today + dt.timedelta(days=10)), "what": opts[0], "why": why}))
    a("POST", f"/api/bookings/{b1}/deploy", {"on": [True, True, True]})
    return {"subnets": [x["id"] for x in admin.state()["subnets"]], "clusters": [ids["anna"], ids["vortigern"]], "dir": DIR, "ask": d2, "booked": b1}


GETS_ADMIN = ["/api/public", "/api/state", "/api/monitor?period=day", "/api/monitor?period=week", "/api/monitor/dashboard.json", "/api/scans", "/api/prism-subnets",
              "/api/audit?q=", "/api/free-subnets/suggest", "/api/vpcs/prism", "/api/tasks", "/api/dns", "/api/monitor/servers", "/api/first-start"]  # 2.3b
# 2.3: the pages of the Maintenance view, read by a maintenance admin only
GETS_MAINT = ["/api/updates", "/api/replication", "/api/db/job", "/api/addons", "/api/maint-admins", "/api/ha", "/api/logs", "/api/pitr"]  # 2.3b: ha, logs; 2.5f: pitr


TiB, GiB = 1024 ** 4, 1024 ** 3
# 2.5d: the volume groups of the sample lab, as a reading keeps them (prism._vgs): those NDB and Kubernetes made, one over iSCSI, and some that nothing uses
PVC = "pvc-6f0b1c52-93de-4a0e-8c1d-2b7e5a90d314"


def _vg(name: str, gib: int, disks: int = 1, **more) -> dict:
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)), "name": name, "size": gib * GiB, "disks": disks, "share": "NOT_SHARED", "descr": "", "hid": False, "at": False, "use": "", "cl": [], **more}


VGS = {"anna": [_vg("ERA_orders-db-01_7969a10f", 300, 3), _vg("ERA_orders-db-02_81c40b2e", 300, 3), _vg("orders-db-logs", 200, 2), _vg(PVC, 20),
                _vg("backup-repository", 4096, 4, share="SHARED", at=True, cl=[{"n": "iqn.1991-05.com.microsoft:web-04.emeagso2026.local", "ip": ""}, {"n": "iqn.1994-05.com.redhat:5d1c77a2e9f", "ip": "10.68.40.77"}]),
                _vg("old-iscsi-data", 256, descr="Test of the old backup server"), _vg("migration-tmp", 1024, 2)],
       "vortigern": [_vg("kafka-archive", 2048, 2)]}
VGS_OF = {n: [[x["name"], x["id"]] for x in VGS["anna"] if x["name"] in names] for n, names in
          (("orders-db-01", ("ERA_orders-db-01_7969a10f", "orders-db-logs")), ("orders-db-02", ("ERA_orders-db-02_81c40b2e",)), ("worker-2", (PVC,)))}
# and what each list of that reading gave: the group on the page of the Prism Central
READ_LISTS = (("clusters", "Clusters", 2), ("hosts", "Nodes", 6), ("vms", "VMs on AHV", 10), ("vmsx", "VMs on ESXi", 0), ("subnets", "Subnets", 9), ("vpcs", "VPCs", 3), ("fips", "Floating IPs", 1),
              ("containers", "Storage containers", 2), ("vgs", "Volume groups", 7), ("iscsi", "iSCSI clients", 2), ("cats", "Categories", 31), ("secpols", "Security policies", 4),
              ("agroups", "Address groups", 3), ("sgroups", "Service groups", 0), ("pps", "Protection policies", 1), ("plans", "Recovery plans", 1), ("rps", "Recovery points", 188), ("entities", "Versions (LCM)", 14))


def inventory(admin) -> list[str]:
    """2.2, the Dependency map: what the Prism Centrals said of anna and vortigern (capacity, storage, protection, VMs), three
    services with their needs, and a day of Flow logs totals. Gives the addresses to record: each VM's page."""
    els = {e["name"]: e for e in admin.state()["elements"]}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    vm = lambda n, ip, app, cpu=4, mem=16, disks=(80,), on=True, owner="": {  # noqa: E731
        "id": f"vm-{n}", "n": n, "p": "ON" if on else "OFF", "h": "AHV", "cpu": cpu, "mem": mem * GiB, "ips": [ip], "o": owner, "pj": "Default",
        "subs": [{"name": "lab-vms", "vlan": "50", "cidr": "10.68.50.0/24", "type": "VLAN"}], "cats": [f"AppType: {app}", "Environment: Production"],
        "host": "", "nics": [{"name": "lab-vms", "vlan": "50", "cidr": "10.68.50.0/24", "type": "VLAN", "ips": [ip]}],
        **osname.kept({"Web": "linux:64:Rocky Linux-9.4", "Database": "linux:64:Red Hat Enterprise Linux-8.10", "Kafka": "linux:64:Ubuntu-24.04"}.get(app, "windows:64:Windows Server 2022 Datacenter"),
                      "Nutanix Guest Tools", ""),  # 2.5d
        "d": [[f"scsi.{i}", d * GiB, "default-container", ""] for i, d in enumerate(disks)] + [[f"scsi.{9 + i}", 0, "", *x] for i, x in enumerate(VGS_OF.get(n, []))]}
    vms = {"anna": [vm(f"web-0{i}", f"10.68.50.{10 + i}", "Web", owner="claire.martin@emeagso2026.local") for i in range(1, 5)]
           + [vm("orders-db-01", "10.68.50.21", "Database", 8, 64, (80, 500)), vm("orders-db-02", "10.68.50.22", "Database", 8, 64, (80, 500))],
           "vortigern": [vm(f"kafka-0{i}", f"10.68.50.{30 + i}", "Kafka", 8, 32, (80, 1000)) for i in range(1, 4)] + [vm("reports-01", "10.68.50.41", "Reports", on=False)]}
    # 2.5e: the VMs of ndb-prod, in high availability over the two clusters: 10.68.40.60 is the address that its two HAProxy share
    for cl, rows in (("anna", (("ndb-haproxy-1", 61), ("ndb-api-1", 63), ("ndb-api-3", 65), ("ndb-repo-1", 66), ("ndb-repo-3", 68), ("ndb-agent-anna", 69))),
                     ("vortigern", (("ndb-haproxy-2", 62), ("ndb-api-2", 64), ("ndb-repo-2", 67), ("ndb-agent-vortigern", 70)))):
        vms[cl] += [vm(n, f"10.68.40.{i}", "Default", 4, 16) for n, i in rows]
    for i, name in enumerate(("anna", "vortigern")):
        e, mine = els[name], vms[name]
        for v, node in zip(mine, [f"{name}-n{1 + k % 3}" for k in range(len(mine))], strict=True):
            v["host"] = node
        meta = {"cap": {"nodes": 3, "cores": 96, "hz": 230e9, "mem": 1536 * GiB, "sto": 61 * TiB, "cpuPct": [31.5, 12.0][i], "memUsed": [912, 380][i] * GiB,
                        "stoUsed": [18.2, 9.6][i] * TiB, "vms": len(mine), "vmsOn": len([v for v in mine if v["p"] == "ON"]), "at": now, "statsAt": now, "vmsAt": now},
                "sto": {"containers": [{"name": "default-container", "max": 30 * TiB, "used": [11.4, 6.1][i] * TiB, "rf": 2, "comp": True, "dedup": "NONE", "ec": "OFF", "internal": False},
                                       {"name": "NutanixManagementShare", "max": None, "used": None, "rf": 2, "comp": False, "dedup": "NONE", "ec": "OFF", "internal": True}],
                        "vgn": len(VGS[name]), "at": now},
                "prot": ({"pds": [{"name": "pd-orders-db", "on": True, "vms": ["orders-db-01", "orders-db-02"], "every": "every 1 hour", "to": ["vortigern"]}],
                          "pps": [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "vms": 4, "to": ["vortigern"]}], "pdsAt": now, "ppsAt": now} if not i
                         else {"pds": [], "pps": [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "vms": 0, "to": ["vortigern"]}], "pdsAt": now, "ppsAt": now})}
        sql("UPDATE element SET meta = coalesce(meta, '{}'::jsonb) || CAST(:m AS jsonb) WHERE id = :i", m=json.dumps(meta), i=e["id"])
        sql("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            k=f"vms:{e['id']}", v=json.dumps({"at": now, "pc": "pc-workload1" if not i else "pc-workload2", "cluster": name, "vms": mine}))
        sql("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            k=f"vgs:{e['id']}", v=json.dumps({"at": now, "pc": "pc-workload1" if not i else "pc-workload2", "iscsi": True, "rows": VGS[name]}))  # 2.5d
    # 2.5a: the newest copy of each VM, with one that is late, for the details of Backup and replication
    ago = lambda m: (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=m)).isoformat(timespec="seconds")  # noqa: E731
    points = {f"vm-{n}": {"at": ago(m), "kind": "CRASH_CONSISTENT", "where": [], "n": k} for n, m, k in
              (("web-01", 22, 24), ("web-02", 22, 24), ("web-03", 138, 22), ("web-04", 22, 24), ("orders-db-01", 41, 48), ("orders-db-02", 41, 48))}
    for pc_, rps in (("pc-workload1", points), ("pc-workload2", {})):
        sql("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
            k=f"pcrp:{els[pc_]['id']}", v=json.dumps({"at": now, "pc": pc_, "rps": rps}))
    ndb_prod(now)
    # 2.5e: the applications by the AppType of these VMs, as a reading adds them; an admin gave two of them a better name and what they need
    from itfactory import apps
    from itfactory.tables import Element
    with db.session() as s:
        for pc in ("pc-workload1", "pc-workload2"):
            apps.from_vms(s, s.get(Element, els[pc]["id"]), True, "automatic scan")
        s.commit()
    els |= {e["name"]: e for e in admin.state()["elements"]}
    need = lambda *xs: [{"id": els[n]["id"], "k": k} for n, k in xs]  # noqa: E731
    for was, body in (("Web", {"name": "orders-web", "desc": "The orders site, four VMs", "needs": need(("orders-prod", "stop"), ("anna", "stop"), ("harbor", "limit"), ("DNS", "stop"))}),
                      ("Reports", {"name": "reports", "desc": "Monthly reports", "needs": need(("orders-prod", "limit"), ("vortigern", "stop"))})):
        ok(admin.put(f"/api/components/{els[was]['id']}", json={"kind": "Application", "env": "Production", **body}))
    ok(admin.delete(f"/api/components/{els['Database']['id']}"))  # the AppType of the database VMs: NDB says these better
    ok(admin.post("/api/components", json={"name": "wiki", "kind": "PostgreSQL", "desc": "The team wiki", "env": "Lab", "vers": [{"product": "PostgreSQL", "version": "16.4"}], "needs": need(("vortigern", "stop"))}))
    hour = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = [("10.68.50.11", "10.68.50.21", 5432, 1800), ("10.68.50.12", "10.68.50.21", 5432, 1500), ("10.68.50.13", "10.68.50.22", 5432, 900),
            ("10.68.50.11", "10.68.40.11", 53, 600), ("10.68.50.21", "10.68.40.11", 53, 120), ("10.68.50.12", "10.68.40.21", 443, 40),
            ("10.68.50.31", "10.68.50.32", 9092, 24000), ("10.68.50.11", "10.68.50.31", 9092, 3100), ("10.68.50.41", "10.68.50.22", 5432, 60),
            ("10.68.50.14", "10.68.50.11", 443, 700), ("10.68.40.99", "10.68.50.21", 22, 9)]
    for k, (src, dst, port, n) in enumerate(rows):
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (:at, :s, :d, :p, 'TCP', :a, :pol, :n)",
            at=hour - dt.timedelta(hours=1 + k % 5), s=src, d=dst, p=port, n=n, a="DROP" if port == 22 else "ALLOW", pol="quarantine" if port == 22 else "app-tier")
    # VPCs and overlay, From Prism: what pc-workload1 has that IT Factory has not
    pcvpcs = [{"name": "prod-vpc", "mode": "nat", "ext": "ext-nat", "subnets": [{"name": "app", "cidr": "10.0.2.0/24", "gw": "10.0.2.1"}, {"name": "db", "cidr": "10.0.3.0/24", "gw": "10.0.3.1"}]},
              {"name": "qa-vpc", "mode": "nat", "ext": "ext-nat", "subnets": [{"name": "qa-web", "cidr": "10.0.10.0/24", "gw": "10.0.10.1"}]},
              {"name": "lab-routed", "mode": "nonat", "ext": "ext-routed", "subnets": [{"name": "lab-apps", "cidr": "10.68.50.0/25", "gw": "10.68.50.1"}]}]
    sql("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        k=f"pcvpcs:{els['pc-workload1']['id']}", v=json.dumps({"at": now, "pc": "pc-workload1", "vpcs": pcvpcs}))
    return [f"/api/clusters/{els[c]['id']}/vms/{v['id']}" for c, xs in vms.items() for v in xs]


def ndb_prod(at: str) -> None:
    """2.5d: an NDB server: the orders on two DB servers, the copy of the reports, and a DB server whose VM no reading has. 2.5e: each is a component."""
    from itfactory import apps, ndb
    from itfactory.tables import Element
    year = dt.date.today().year
    facts = lambda v, made, **more: {"properties": [{"name": "version", "value": v}], "dateCreated": made, "eraCreated": True, **more}  # noqa: E731
    inside = lambda *names: [{"name": n, "databaseName": n, "info": {"info": {"created_by": "user"}}} for n in names]  # noqa: E731
    server = lambda i, name, vm, ip, cl, kind="postgres_database", state="UP": {"id": i, "name": name, "vmClusterName": vm, "ipAddresses": [ip], "nxClusterId": cl, "status": state, "databaseType": kind, "eraVersion": "2.9"}  # noqa: E731
    got = ndb.parse({
        "clusters": [{"id": "n1", "name": "anna"}, {"id": "n2", "name": "vortigern"}],
        "dbservers": [server("s1", "pg-orders-1", "orders-db-01", "10.68.50.21", "n1"), server("s2", "pg-orders-2", "orders-db-02", "10.68.50.22", "n1"),
                      server("s3", "pg-reports", "reports-01", "10.68.50.41", "n2"), server("s4", "ora-hr-old", "ora-hr-old", "10.68.61.9", "n2", "oracle_database", "DOWN")],
        "databases": [{"id": "d1", "name": "orders-prod", "databaseName": "orders", "type": "postgres_database", "status": "READY", "timeMachineId": "t1", "clustered": True,
                       "databaseNodes": [{"dbserverId": "s1", "primary": True}, {"dbserverId": "s2", "primary": False}], "linkedDatabases": inside("orders", "invoices", "stock"),
                       **facts("18.1", f"{year}-03-04 08:30:00")},
                      {"id": "d2", "name": "HRPRD", "databaseName": "HRPRD", "type": "oracle_database", "status": "READY", "databaseNodes": [{"dbserverId": "s4"}], **facts("19.0.0.0", f"{year - 1}-11-20 16:02:00")}],
        "clones": [{"id": "c1", "name": "orders-reports", "databaseName": "orders", "type": "postgres_database", "status": "READY", "clone": True, "parentTimeMachineId": "t1",
                    "databaseNodes": [{"dbserverId": "s3", "primary": True}], "linkedDatabases": inside("orders", "invoices"),
                    **facts("18.1", f"{year}-06-11 09:12:00", metadata={"lastRefreshTimestamp": (dt.datetime.now() - dt.timedelta(days=2)).strftime("%Y-%m-%d 02:00:11")})}],
        "tms": [{"id": "t1", "name": "orders-prod_TM", "databaseId": "d1", "sla": {"name": "Gold"}}]})
    with db.session() as s:
        e = Element(name="ndb-prod", kind="Database service", env="Production", ips=["10.68.40.60"], fqdns=["ndb.emeagso2026.local"], descr="Nutanix Database Service",
                    meta={"pc": "", "ndb": {"url": "https://ndb.emeagso2026.local", "err": "", "at": at, "on": True, "seen": "2 database(s), 1 clone(s), 4 DB server(s), 1 time machine(s)"}})
        s.add(e)
        s.flush()
        ndb.keep(s, e, got | {"networks": []}, at)
        apps.from_ndb(s, e, got, at, "automatic scan")
        s.commit()


def two_five_e(admin, monkeypatch) -> list[str]:
    """2.5e: an NSX Manager (tests/fakensx.py), and the team of the orders: its databases and its applications are on the map of Bob too. Gives the addresses to record."""
    import fakensx
    fakensx.Nsx().install(monkeypatch)
    acc = ok(admin.post("/api/accounts", json={"name": fakensx.LOGIN, "desc": "NSX, role Auditor", "passwords": {"": "Demo-Nsx-Passw0rd"}}))["id"]
    monkeypatch.setattr(fakensx, "PW", "Demo-Nsx-Passw0rd")
    nsx = ok(admin.post("/api/components", json={"name": "nsx-prod", "kind": "NSX Manager", "env": "Production", "fqdns": ["nsx-prod.emeagso2026.local"], "ips": ["10.68.40.31"]}))["id"]
    assert ok(admin.put(f"/api/components/{nsx}/nsx", json={"url": "https://nsx-prod.emeagso2026.local", "acc": acc, "env": "", "on": True, "add": True}))["ok"]
    team = next(t["id"] for t in admin.state()["teams"] if t["name"] == "App developers")
    for e in admin.state()["elements"]:
        if e["name"] in ("orders-web", "orders-prod", "orders-reports", "reports"):
            body = {k: e[k] for k in ("name", "kind", "desc", "env", "fqdns", "ips", "restricted", "all", "part")}
            ok(admin.put(f"/api/components/{e['id']}", json=body | {"team": team, "needs": [{"id": d["id"], "k": d["k"]} for d in e["deps"] if d.get("id")],
                                                                     "groups": [{"ids": d["ids"], "need": d["need"], "k": d["k"]} for d in e["deps"] if d.get("ids")]}))
    return ["/api/components/views", "/api/map/apps", f"/api/components/{nsx}/nsx"]


def gone_nets(admin) -> tuple[list[str], dict]:
    """2.5d, the Delete of Subnets and VLANs: where each subnet is, and what taking it off the list would write, its VMs or not."""
    pages, looks = [], {}
    for x in admin.state()["subnets"]:
        pages.append(f"/api/itops/places?ids={x['id']}")
        for anyway in (False, True):
            r = admin.post("/api/itops/look", json={"op": "clean", "items": [], "net": [x["id"]], "anyway": anyway})
            if r.status_code == 200:
                looks[x["id"] + ("!" if anyway else "")] = r.json()
    return pages, looks


def addons(admin, box: pathlib.Path, monkeypatch) -> None:
    """2.2, Administration, Add-ons: the updater of the server, Flow logs on and reporting, ZTF on from a copy in Harbor."""
    for d in ("inbox", "requests", "status"):
        (box / d).mkdir()
    (box / "updater.json").write_text(json.dumps({"updater": "2", "signers": ["it-factory-release (SHA256:3fJk2v9QmW7cR1tYb8LhN0aZp4sUe6xGdKo5iTq)"], "app": "/opt/it-factory",
                                                  "profiles": ["builtin-db", "flows", "ztf"],
                                                  "env": {"FLOWS_ADDRESS": "10.68.40.40", "FLOWS_PORT": "5514", "ZTF_IMAGE": "it-factory-ztf:2.1.1",
                                                          "ZTF_BASE_IMAGE": "naboo.emeagso2026.local/it-factory/ztf:2.1.1"}}))
    (box / "ztf.token").write_text("demo")
    monkeypatch.setattr(config, "UPDATES_DIR", str(box))
    monkeypatch.setattr(ztf, "TOKEN_FILE", str(box / "ztf.token"))
    monkeypatch.setattr(ztf, "health", lambda: {"ok": True, "ztf": "ztf, version 2.1.1", "running": 0})
    job = ok(admin.post("/api/addons/flows", json={"turn": "on"}))["id"]
    (box / "requests" / f"{job}.json").unlink()
    at = dt.datetime.now(dt.timezone.utc)
    lines = [" Container it-factory-flows-1  Created", " Container it-factory-flows-1  Started", "", "The receiver listens on 10.68.40.40 port 5514 (TCP and UDP)."]
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "addon", "addon": "flows", "turn": "on", "by": "alice@lab.test", "state": "done", "rc": 0,
                                                            "startedAt": (at - dt.timedelta(minutes=6)).isoformat(timespec="seconds"),
                                                            "endedAt": (at - dt.timedelta(minutes=5)).isoformat(timespec="seconds"), "lines": lines}))
    pcs = ["10.68.40.100", "10.68.40.101"]
    ok(admin.put("/api/flows-settings", json={"on": True, "tcp": True, "udp": False, "allow": pcs, "vm": 14, "day": 90}))
    r = flows.Receiver()
    r.settings({"allow": pcs})
    vms = ["10.68.50.11", "10.68.50.12", "10.68.50.13", "10.68.50.14", "10.68.50.31"]  # the sample VMs (inventory below): web to gitlab and harbor
    for i in range(2400):
        r.line(pcs[i % 3 == 0], f"src={vms[i % len(vms)]} dst=10.68.40.{20 + i % 2} dport=443 proto=6 action=ALLOW policy=app-tier".encode(), "tcp")
    r.line(pcs[0], b"<14>1 2026-12-16T09:41:02Z pc-workload1 flowd - - - Flow service heartbeat seq=1182", "tcp")
    r.line("10.68.40.99", b"src=10.68.50.9 dst=10.68.40.20 dport=22 proto=6 action=DROP", "udp")
    r.minute_lines = 2400
    flows.save(r.take(), r.status(), at)
    from itfactory import relay
    relay.tick()  # 2.3: the relay reads the status the updater wrote: the add-on task ends
GETS_USER = ["/api/public", "/api/state", "/api/tasks"]


def two_three(admin, maint) -> None:
    """2.3a: the maintenance group and a named local account, DNS namespaces, the numbers of the server, jobs in the task table."""
    ok(maint.put("/api/maint-admins", json={"dir": DIR, "name": "IT-Factory-Maintenance"}))
    ok(maint.post("/api/local-accounts", json={"name": "jeremie"}))  # its one-time password is shown once, never recorded
    subnets = {x["name"]: x["id"] for x in admin.state()["subnets"]}
    ok(admin.put("/api/dns", json={"namespaces": [
        {"name": "Lab", "domain": "emeagso2026.local", "servers": ["10.68.40.11", "10.68.40.12"], "subnets": [subnets["Management"], subnets["Storage"]]},
        {"name": "Lab VMs", "domain": "lab.emeagso2026.local", "servers": ["10.68.50.53"], "subnets": [subnets["Lab VMs"]]}]}))
    base = dt.datetime.now(dt.timezone.utc)
    hour = [{"at": (base - dt.timedelta(minutes=60 - i)).isoformat()[:16], "cpu": round(21 + 9 * ((i * 7) % 11) / 10, 1), "mem": 9.4e9 + 1.5e8 * (i % 5),
             "iops": round(55 + (i * 13) % 40, 1), "mbs": round(2.4 + (i % 4) * 0.3, 1), "db": round(70 + (i * 17) % 35, 1)} for i in range(60)]
    last = {"at": base.isoformat(timespec="seconds"), "cpu": hour[-1]["cpu"], "mem": {"total": 16.4e9, "available": 6.9e9, "used": 9.5e9},
            "disks": {"sda": {"rio": 1.8, "wio": 9.6, "rmb": 0.02, "wmb": 0.35}, "sdb": {"rio": 31.0, "wio": 58.4, "rmb": 1.1, "wmb": 2.4}},
            "app": {"cpu": 6.1, "mem": 598e6, "rio": 0.3, "wio": 3.1, "rmb": 0.0, "wmb": 0.04}, "db": {"reads": 38.5, "writes": 52.0, "conns": 14, "size": 296e6}}
    sql("INSERT INTO setting (key, value) VALUES ('hoststats:it-factory-1', CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        v=json.dumps({"at": last["at"], "cpus": 4, "last": last, "hour": hour}))
    st = sql("SELECT value FROM setting WHERE key = 'flows_status'")
    if st:  # 2.2 wrote one status: in 2.3 each receiver writes its own, with its container
        v = {**st[0][0], "container": {"cpu": 1.2, "mem": 94e6, "rio": 0, "wio": 0.4, "rmb": 0, "wmb": 0.01}}
        sql("INSERT INTO setting (key, value) VALUES ('flows_status:it-factory-1', CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value", v=json.dumps(v))
        sql("DELETE FROM setting WHERE key = 'flows_status'")
    now_ = base.replace(microsecond=0)
    sub_ids = {x["name"]: x["id"] for x in admin.state()["subnets"]}
    jobs = [("scan", sub_ids["Lab VMs"], "Scan of Lab VMs (10.68.50.0/24)", "running", 254, 118, 0, 0, "", 2),
            ("prism", "", "Reading pc-workload1", "queued", 0, 0, 0, 0, "", 0),
            ("scan", sub_ids["Management"], "Scan of Management (10.68.40.0/24)", "done", 254, 254, 0, 0, "41 answered, 213 silent", 90),
            ("prism", "", "Reading pc-workload2", "done", 0, 0, 4, 4, "2 clusters, 6 nodes", 75),
            ("automation", "", "DEM-0003, step 2 of 3: Create the VM", "failed", 0, 0, 3, 2, "Prism Central answered 403: the account may not create VMs in this project", 130),
            ("s3", "", "Export to S3", "done", 0, 0, 0, 0, "it-factory-2026-12-16.enc, 2.1 MB", 300)]
    with db.session() as s:
        for kind, ref, title, state, total, done, steps, step, detail, ago in jobs:
            started, live = now_ - dt.timedelta(minutes=ago + 2), state in ("running", "queued")
            s.add(Task(id=new_id(), kind=kind, ref=ref, title=title, server="it-factory-1", state=state, step=step, steps=steps, done=done, total=total,
                       by="alice@lab.test", by_name="Alice Admin", see="admin", detail=detail, started=started, beat=now_ if live else started,
                       ended=None if live else now_ - dt.timedelta(minutes=ago)))
        s.commit()
def two_three_c(admin, maint) -> dict:
    """2.3c: places and lines for the map of the whole company, components placed, Disaster recovery set; the addresses the new pages read."""
    from test_2_3c_map import places_body
    ok(admin.put("/api/places", json=places_body({})))
    st = admin.state()
    p = {x["name"]: x["id"] for x in st["places"]["places"]}
    els = {e["name"]: e["id"] for e in st["elements"]}
    rows = [{"id": els["anna"], "place": p["DC1"]}, {"id": els["vortigern"], "place": p["DC2"]}, {"id": els["tor-a"], "place": p["B12"], "u": 40, "uh": 1},
            {"id": els["tor-b"], "place": p["B12"], "u": 41, "uh": 1}, {"id": els["orders-web"], "place": p["DC1"]},
            {"id": els["reports"], "place": p["DC2"]}]
    ok(admin.put("/api/places/where", json={"rows": rows}))
    acc = next(a["id"] for a in st["accounts"] if a["name"] == "svc-prism-net")  # writes recovery plans after an approval
    ok(admin.put("/api/dr/settings", json={"acc": acc, "testBase": 3000}))
    world = ok(admin.get("/api/map/world"))
    region = next((r["id"] for r in world.get("regions", []) if r.get("name") == "EMEA"), "")
    gets = [f"/api/map/region?id={region}", f"/api/map/site?id={p['DC1']}&view=logical", f"/api/map/site?id={p['DC1']}&view=physical", f"/api/map/rack?id={p['B12']}",
            f"/api/map/focus?ref=c:{els['orders-web']}&depth=1", f"/api/map/talk?id={region}&by=site", "/api/map/find?q=web", "/api/map/world"]
    vm = next((h["ref"] for h in ok(admin.get("/api/map/find?q=web")).get("hits", []) if str(h.get("ref", "")).startswith("v:")), "")
    if vm:
        gets.append(f"/api/map/focus?ref={vm}&depth=1")
    # a user sees a site only where they have something: the world, Go to and their pages
    return {"admin": gets + ["/api/dr", "/api/storage", "/api/backups", "/api/places/stands"], "user": ["/api/map/world", "/api/map/find?q=web", "/api/dr", "/api/storage", "/api/backups"],
            "maint": ["/api/break-glass"]}


# The test directory is a stand-in with no LDAP server behind it: its two answers are written here, as a real one gives them.
GROUP_LIST = [("Admins", 2), ("Users", 14), ("Network", 3), ("Platform", 4), ("Security", 2)]


def two_four_a(admin) -> dict:
    """2.4a: Security for Nutanix Flow on pc-workload1 (its rules kept as a reading keeps them), and vcenter01 read.

    The VMs of anna and vortigern are those of inventory(); Flow logs totals of the last hours lie over the rules.
    """
    from urllib.parse import quote

    from itfactory import security, vcenter
    from itfactory.core import put_setting
    from itfactory.tables import Element
    els = {e["name"]: e for e in admin.state()["elements"]}
    cat = lambda *xs: list(xs)  # noqa: E731  categories by name: the reading gives names for ids
    rule = lambda sec, **x: {"t": "APPLICATION", "sec": sec, "src": x.get("src", []), "dst": x.get("dst", []), "in": x.get("inb", False), "sall": x.get("sall", False),  # noqa: E731
                             "dall": x.get("dall", False), "snet": "", "dnet": "", "sag": x.get("sag", []), "dag": x.get("dag", []), "svc": [], "ports": x.get("ports", []), "act": ""}
    pols = [
        {"id": "p-web", "name": "web-app", "type": "APPLICATION", "state": "ENFORCE", "hits": True, "secured": cat("AppType: Web"), "rules": [
            rule(cat("AppType: Web"), sag=["ag-office"], inb=True, ports=["TCP 443"]),
            rule(cat("AppType: Web"), src=cat("AppType: Web"), inb=True, ports=["TCP 443"]),
            rule(cat("AppType: Web"), dst=cat("AppType: Database"), ports=["TCP 5432"]),
            rule(cat("AppType: Web"), dst=cat("AppType: Kafka"), ports=["TCP 9092"]),
            rule(cat("AppType: Web"), dag=["ag-dns"], ports=["UDP 53", "TCP 53"]),
            rule(cat("AppType: Web"), dag=["ag-harbor"], ports=["TCP 443"])]},
        {"id": "p-db", "name": "orders-db", "type": "APPLICATION", "state": "MONITOR", "secured": cat("AppType: Database"), "rules": [
            rule(cat("AppType: Database"), src=cat("AppType: Web"), inb=True, ports=["TCP 5432"]),
            rule(cat("AppType: Database"), src=cat("AppType: Reports"), inb=True, ports=["TCP 5432"]),
            rule(cat("AppType: Database"), sall=True, inb=True, ports=["TCP 22"]),
            rule(cat("AppType: Database"), dag=["ag-dns"], ports=["UDP 53"])]},
        {"id": "p-kafka", "name": "kafka", "type": "APPLICATION", "state": "ENFORCE", "secured": cat("AppType: Kafka"), "rules": [
            rule(cat("AppType: Kafka"), src=cat("AppType: Web"), inb=True, ports=["TCP 9092"]),
            {"t": "INTRA_GROUP", "sec": cat("AppType: Kafka"), "act": "ALLOW", "ports": []},
            rule(cat("AppType: Kafka"), dall=True)]},
        {"id": "p-iso", "name": "isolate-lab-prod", "type": "ISOLATION", "state": "ENFORCE", "secured": [], "rules": [
            {"t": "TWO_ENV_ISOLATION", "src": cat("Environment: Lab"), "dst": cat("Environment: Production")}]},
    ]
    vms = []
    for name, cl in (("anna", "anna-uuid"), ("vortigern", "vort-uuid")):
        kept = sql("SELECT value FROM setting WHERE key = :k", k=f"vms:{els[name]['id']}")[0][0]
        vms += [{"id": v["id"], "name": v["n"], "ips": v["ips"], "cats": v["cats"], "cluster": cl} for v in kept["vms"]]
    got = {"secpols": pols, "cats": {}, "vms": vms, "took": 12.4, "calls": 41,
           "agroups": [{"id": "ag-office", "name": "Office users", "nets": ["10.68.0.0/16"]}, {"id": "ag-dns", "name": "AD DNS", "nets": ["10.68.40.11/32"]},
                       {"id": "ag-harbor", "name": "Harbor", "nets": ["10.68.40.21/32"]}], "sgroups": []}
    with db.session() as s:
        pc = s.get(Element, els["pc-workload1"]["id"])
        targets = {"anna-uuid": s.get(Element, els["anna"]["id"]), "vort-uuid": s.get(Element, els["vortigern"]["id"])}
        security.keep_flow(s, pc, got, targets, "")
        s.commit()
    sid = ok(admin.get("/api/security/sources"))["sources"][0]["id"]
    web01 = next(x["ref"] for x in ok(admin.get("/api/security/find?q=web-01"))["items"] if x["name"] == "web-01")
    pids = [x["id"] for x in ok(admin.get("/api/security/protections"))["policies"]]
    m = lambda ref: "/api/security/map?ref=" + quote(ref, safe="")  # noqa: E731  as the page asks: encodeURIComponent
    # vcenter01, read: two clusters, the port groups of its switches
    vc = ok(admin.post("/api/components", json={"name": "vcenter01", "kind": "vCenter", "fqdns": ["vcenter01.emeagso2026.local"], "ips": ["10.68.40.30"]}))["id"]
    inv = {"version": "8.0.3.00400", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "wsErr": "", "hosts": [], "dvs": [],
           "clusters": [{"id": "domain-c8", "name": "vsphere-prod", "storage": "vSAN", "ha": True, "drs": True, "vms": 42, "hosts": []}],
           "pgs": [{"name": "pg-management", "kind": "distributed", "sw": "dvs-prod", "vlan": 40, "trunk": [], "pvlan": None, "hosts": ["esx01", "esx02", "esx03"]},
                   {"name": "pg-lab-vms", "kind": "distributed", "sw": "dvs-prod", "vlan": 50, "trunk": [], "pvlan": None, "hosts": ["esx01", "esx02", "esx03"]},
                   {"name": "pg-backup", "kind": "distributed", "sw": "dvs-prod", "vlan": 130, "trunk": [], "pvlan": None, "hosts": ["esx01", "esx02", "esx03"]},
                   {"name": "pg-trunk-nsx", "kind": "distributed", "sw": "dvs-prod", "vlan": None, "trunk": [[200, 299]], "pvlan": None, "hosts": ["esx01", "esx02", "esx03"]},
                   {"name": "VM Network", "kind": "standard", "sw": "vSwitch0", "vlan": 0, "trunk": [], "pvlan": None, "hosts": ["esx01", "esx02", "esx03"]}]}
    with db.session() as s:
        put_setting(s, vcenter.inv_key(vc), inv)
        s.commit()
    admin_gets = ["/api/security/map?ref=", m(web01), m(f"cat:{sid}:AppType: Web"), m(f"cat:{sid}:AppType: Database"), "/api/security/protections",
                  "/api/security/sources", "/api/security/find?q=web"] + [f"/api/security/policies/{p}" for p in pids] + ["/api/vcenter/portgroups"]
    return {"admin": admin_gets, "user": ["/api/security/map?ref=", "/api/security/protections", "/api/security/find?q=web"]}


def directory_answers(dir_id: str) -> dict:
    groups = [{"n": n, "dn": f"CN={n},OU=Groups,DC=lab,DC=test", "ou": "Groups", "m": m} for n, m in GROUP_LIST]
    ok = lambda body: {"status": 200, "type": "application/json", "body": body}  # noqa: E731
    people = [{"dir": dir_id, "name": name, "sam": sam, "login": f"{sam}@lab.test", "status": "Active", "groups": of, "of": of}
              for name, sam, of in [("Alice Admin", "alice", ["Admins"]), ("Bob User", "bob", ["Users"]), ("Carol User", "carol", ["Network", "Users"]),
                                    ("Dan Ops", "dan", ["Platform", "Users"]), ("Eve Sec", "eve", ["Security", "Users"])]]
    return {f"GET /api/dirs/{dir_id}/status": ok({"status": "The server answers"}), f"GET /api/dirs/{dir_id}/groups?q=": ok({"sso": False, "groups": groups}),
            f"GET /api/export/people?g={dir_id}%7CAdmins": ok({"people": people, "problems": []})}


def record(b: Browser, paths: list[str]) -> dict:
    """What IT Factory answers to each address: its status and its JSON (or text)."""
    out = {}
    for p in paths:
        r = b.get(p)
        kind = r.headers.get("content-type", "")
        out["GET " + p] = {"status": r.status_code, "type": kind.split(";")[0], "body": r.json() if "json" in kind else r.text}
    return out


def two_four_b(monkeypatch, tmp_path) -> dict:
    """2.4b: the vault has its own key, three key shares, and mirror-1 asks for its keys after a restart (locked 12 minutes: the alarm)."""
    import base64

    from itfactory import config, crypto, keys
    from itfactory.tables import ReadonlyServer, now
    vfile = tmp_path / "vault.key"
    vfile.write_text(crypto.new_key())
    monkeypatch.setattr(config, "VAULT_KEY_FILE", str(vfile))
    crypto.forget()
    with db.session() as s:
        keys.give_vault_key(s, "Jérémie Moreau")
        keys.make_shares(s, "Jérémie Moreau", ["jeremie@local", "a.martin", "s.dubois"])  # shown once, never recorded
        me = keys.identity()
        s.add(ReadonlyServer(name="mirror-1", address="10.70.12.20", idpub=base64.b64encode(keys.pub_raw(me.public_key())).decode(), slot="ro_mirror_1",
                             meta={"site": "DC2 · Lyon", "dns": "mirror-1.emeagso2026.local", "auto": False}))
        s.commit()
    from starlette.testclient import TestClient

    from conftest import APP
    c = TestClient(APP, base_url="https://it-factory.test", headers={"X-It-Factory": "1"})
    one = keys.OneTime()
    asked = ok(c.post("/api/readonly/ask", json=keys.signed(me, {"server": "mirror-1", "at": now().isoformat(timespec="seconds"), "pub": one.public(), "why": "restart",
                                                                   "version": "2.4b"})))
    from itfactory.tables import ReadonlyAsk
    with db.session() as s:  # it came from its registered address (the test client has none)
        a = s.get(ReadonlyAsk, asked["id"])
        a.pub = {**a.pub, "from": "10.70.12.20"}
        s.commit()
    since = (now() - dt.timedelta(minutes=12)).isoformat(timespec="seconds")
    ok(c.post("/api/readonly/status", json=keys.signed(me, {"server": "mirror-1", "at": now().isoformat(timespec="seconds"), "open": False, "vault": False, "left": 0,
                                                             "reason": "", "lockedSince": since})))
    return {"maint": ["/api/keys"]}


def two_five_f(monkeypatch, box: pathlib.Path) -> None:
    """2.5f: two servers with their last drill, and Restore to any minute on for a month, with a restored minute to compare."""
    from itfactory import aside, config
    from itfactory.core import put_setting
    from itfactory.routes import ha, pitr
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    sec = box / "secrets"
    sec.mkdir(exist_ok=True)
    monkeypatch.setattr(config, "SECRETS_DIR", str(sec))
    rows = []
    for d in range(29, -1, -1):  # in full each week, the differences each night
        t = now - dt.timedelta(days=d, hours=7, minutes=20 + d % 5)
        full = d % 7 == 1 or not rows
        rows.append({"label": t.strftime("%Y%m%d-%H%M%S") + ("F" if full else "D"), "type": "full" if full else "diff", "start": iso(t - dt.timedelta(minutes=1)), "stop": iso(t),
                     "size": 212_000_000 + (29 - d) * 600_000, "stored": 48_000_000 if full else 2_100_000 + (29 - d) * 40_000, "db": 1})
    when = iso(now - dt.timedelta(days=2, hours=3, minutes=12))
    with db.session() as s:
        counts = {k: s.execute(sql_text(f"SELECT count(*) FROM {k}")).scalar() for k, _ in pitr.COUNTS}
        counts["audit"] -= 41  # what was done since that minute
        put_setting(s, ha.KEY, {"pub": "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIL0G9p4uJ0q3H4m8Kk1m3mZ2cQ2m1m5cZcVJmQpQw3aD it-factory-servers", "fp": "SHA256:Vn2sQ0bWmX4uRk8cTz6JpL1aYh3eDf9GiN7oKq5rBtE",
                                "at": iso(now - dt.timedelta(days=31)), "by": "Jérémie Moreau"})
        put_setting(s, ha.DRILL, {"at": iso(now - dt.timedelta(days=9, hours=2)), "lost": "it-factory-1", "next": "it-factory-2", "seconds": 11, "marks": 20, "gone": 0, "servers": 2, "note": ""})
        s.commit()
    hello = json.loads((box / "updater.json").read_text())
    hello |= {"updater": "3", "secrets": True, "vip": {"address": "10.68.40.70", "here": True},
              "ha": {"servers": [{"name": "it-factory-1", "ip": "10.68.40.71", "site": "Paris DC1", "role": "primary", "added": iso(now - dt.timedelta(days=31))},
                                 {"name": "it-factory-2", "ip": "10.68.40.72", "site": "Lyon DC2", "role": "replica", "added": iso(now - dt.timedelta(days=31))}]},
              "pitr": {"on": True, "bucket": "it-factory-pitr", "endpoint": "objects.emeagso2026.local", "at": iso(now), "state": "ok", "backups": rows, "from": rows[0]["stop"],
                       "stored": sum(x["stored"] for x in rows) + 640_000_000, "checked": {"at": rows[-2]["stop"], "ok": True}, "copy": {"when": when, "counts": counts}}}
    (box / "updater.json").write_text(json.dumps(hello))
    monkeypatch.setattr(ha, "_lag", lambda c: {"10.68.40.72": {"state": "streaming", "bytes": 0}})
    monkeypatch.setattr(aside, "seen", lambda ip: {"status": "ok", "server": "it-factory-1"})
    monkeypatch.setattr(pitr, "_archived", lambda c: {"at": iso(dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=23)), "bad": ""})


def two_four_c(admin, user, monkeypatch) -> dict:
    """2.4c: Kubernetes in Security (nkp-prod: the stand-in cluster of tests/test_2_4c.py, read through its own read-only account), Administration
    Clouds with a cloud site on the map, the user's own clouds, and the user's kubeconfigs in My secrets (edge-lab ends in 20 days: the reminder).
    """
    from urllib.parse import quote

    import yaml
    from test_2_4c import TOKEN, Stand, cert, kubeconfig

    from itfactory import k8s
    monkeypatch.setattr(k8s, "http", Stand())
    ok(admin.post("/api/security/k8s", json={"name": "nkp-prod", "url": "https://nkp-prod-api.emeagso2026.local:6443", "ca": "", "token": TOKEN}))
    # a cloud site in EMEA, beside DC1 and DC2: the places as they are, and AWS Paris
    st = admin.state()
    places = st["places"]["places"]
    links = [{**k, "a_dev": k.get("aDev") or "", "b_dev": k.get("bDev") or ""} for k in st["places"]["links"]]  # the state names them aDev and bDev
    emea = next(x["id"] for x in places if x["name"] == "EMEA")
    keep = [{k: x[k] for k in ("id", "kind", "name", "parent", "meta") if k in x} for x in places]
    keep.append({"id": "new:aws", "kind": "site", "name": "AWS Paris", "parent": emea, "meta": {"type": "cloud", "provider": "AWS eu-west-3"}})
    ok(admin.put("/api/places", json={"places": keep, "links": links}))
    aws_paris = next(x["id"] for x in admin.state()["places"]["places"] if x["name"] == "AWS Paris")
    for name, desc in (("aws-prod-console", "AWS console, after an approval"), ("aws-prod-read", "SecurityAudit, for the readings of 2.6"),
                       ("azure-shared-read", "Reader, for the readings of 2.6")):
        ok(admin.post("/api/accounts", json={"name": name, "desc": desc, "passwords": {"": "Demo-Cloud-Passw0rd-" + name}}))
    team = {}
    for name, group in (("Cloud team", "Admins"), ("App developers", "Users")):
        team[name] = ok(admin.post("/api/teams", json={"name": name, "groups": [f"{DIR}|{group}"]}))["id"]
    vault = {a["name"]: a["id"] for a in ok(admin.get("/api/clouds"))["vault"]}
    ok(admin.put("/api/clouds/providers", json={"on": {"gcp": False}}))
    company = lambda **b: ok(admin.post("/api/clouds/accounts", json={"regions": [], "envs": [], "seen": "all", **b}))  # noqa: E731
    company(provider="aws", name="aws-prod", ids={"account": "123456789012"}, regions=["eu-west-3", "eu-central-1"], envs=["Production"], team=team["Cloud team"],
            console="https://123456789012.signin.aws.amazon.com/console", vault=[vault["aws-prod-console"], vault["aws-prod-read"]], place=aws_paris,
            purpose="The shop, in production")
    company(provider="azure", name="azure-shared", ids={"tenant": "4f1c0d2e-77a1-4b5e-9f3a-0c6be2a9e2a9", "subscription": "9b7d5c31-2e44-4f0a-8d1b-6a2f7e9901c3"},
            regions=["francecentral"], envs=["Production", "Test"], team=team["Cloud team"], seen="admins", vault=[vault["azure-shared-read"]])
    company(provider="ovh", name="ovh-backup", ids={"project": "7e3a91c2d0b84f55a1c0"}, regions=["GRA"], envs=["Backups"], seen="admins")
    aws = next(x["id"] for x in ok(admin.get("/api/clouds"))["accounts"] if x["name"] == "aws-prod")
    for name, cidr in (("VPC prod", "10.80.0.0/16"), ("shop-app-a", "10.80.1.0/24")):
        ok(admin.post("/api/subnets", json={"name": name, "cidr": cidr, "envs": [], "who": "all"}))
    nets = {n["cidr"]: n["id"] for n in admin.state()["subnets"]}
    for cidr in ("10.80.0.0/16", "10.80.1.0/24"):
        ok(admin.put(f"/api/clouds/accounts/{aws}/subnets", json={"subnet": nets[cidr]}))
    # the user: three kubeconfigs, a login for their own cloud, their own clouds
    cfg = kubeconfig(days=700)
    cfg["clusters"][0]["cluster"]["server"] = "https://cka-lab-api.emeagso2026.local:6443"
    cfg["clusters"][1]["cluster"]["server"] = "https://nkp-dev-api.emeagso2026.local:6443"
    cfg["users"][1]["user"]["exec"]["args"][-1] = "--oidc-issuer-url=https://idp.emeagso2026.local"
    ok(user.post("/api/secrets/kubeconfig", json={"name": "cka-lab-admin", "purpose": "The day nothing else works", "text": yaml.safe_dump(cfg, sort_keys=False)}))
    nkp = {"apiVersion": "v1", "kind": "Config", "current-context": "bob@nkp-dev",
           "clusters": [{"name": "nkp-dev", "cluster": {"server": "https://nkp-dev-api.emeagso2026.local:6443",
                                                        "certificate-authority-data": cert("kubernetes", "", days=3650, ca=True)[0]}}],
           "users": [{"name": "bob-oidc", "user": {"exec": {"apiVersion": "client.authentication.k8s.io/v1", "command": "kubectl",
                                                            "args": ["oidc-login", "get-token", "--oidc-issuer-url=https://idp.emeagso2026.local"]}}}],
           "contexts": [{"name": "bob@nkp-dev", "context": {"cluster": "nkp-dev", "user": "bob-oidc", "namespace": "shop"}},
                        {"name": "bob@nkp-dev-monitoring", "context": {"cluster": "nkp-dev", "user": "bob-oidc", "namespace": "monitoring"}}]}
    ok(user.post("/api/secrets/kubeconfig", json={"name": "nkp-dev", "purpose": "Every day, through kubelogin", "text": yaml.safe_dump(nkp, sort_keys=False)}))
    crt, key = cert("bob", "developers", days=20)
    edge = {"apiVersion": "v1", "kind": "Config", "current-context": "bob@edge-lab",
            "clusters": [{"name": "edge-lab", "cluster": {"server": "https://edge-lab-api.emeagso2026.local:6443"}}],
            "users": [{"name": "bob", "user": {"client-certificate-data": crt, "client-key-data": key}}],
            "contexts": [{"name": "bob@edge-lab", "context": {"cluster": "edge-lab", "user": "bob"}}]}
    ok(user.post("/api/secrets/kubeconfig", json={"name": "edge-lab", "purpose": "The edge lab, for the demo", "text": yaml.safe_dump(edge, sort_keys=False)}))
    ok(user.post("/api/secrets", json={"kind": "password", "name": "bob-aws-ro", "value": "Demo-Cloud-Passw0rd-bob-aws-ro"}))
    secrets = user.state()["secrets"]
    keyid = next(x["id"] for x in secrets if x["name"] == "bob-aws-ro")
    ok(user.post("/api/my-clouds", json={"provider": "aws", "name": "bob-sandbox", "ids": {"account": "345678901234"}, "regions": ["eu-west-3"],
                                         "purpose": "Tests of the shop app", "secrets": [keyid]}))
    mine = ok(user.post("/api/my-clouds", json={"provider": "azure", "name": "lab-subscription", "ids": {"subscription": "2c4e8a10-3b6f-4d21-9e0c-5f1a2b3c77fa"},
                                                "regions": ["francecentral"], "purpose": "Training"}))["mine"]
    ok(user.post(f"/api/my-clouds/{next(x['id'] for x in mine if x['name'] == 'lab-subscription')}/share", json={"team": team["App developers"]}))
    mine = ok(user.post("/api/my-clouds", json={"provider": "scaleway", "name": "scw-tests", "ids": {"project": "1a2b3c4d5e6f9f3e"}, "regions": ["fr-par"],
                                                "purpose": "Object storage tests"}))["mine"]
    ok(user.post(f"/api/my-clouds/{next(x['id'] for x in mine if x['name'] == 'scw-tests')}/ask"))
    # each kubeconfig as the page opens it, its keys hidden: what the demo answers, even to Show the key
    kube = {}
    for x in (x for x in secrets if x["type"] == "kubeconfig"):
        body = ok(user.post(f"/api/secrets/{x['id']}/kubeconfig/get", json={"how": "hidden"}))
        kube[f"POST /api/secrets/{x['id']}/kubeconfig/get"] = {"status": 200, "type": "application/json", "body": {**body, "name": x["name"] + ".yaml"}}
    api = next(x["ref"] for x in ok(admin.get("/api/security/find?q=api"))["items"] if x["kind"] == "Deployment")
    pay = next(x["ref"] for x in ok(admin.get("/api/security/find?q=payments"))["items"] if x["kind"] == "Namespace")
    m = lambda ref: "/api/security/map?ref=" + quote(ref, safe="")  # noqa: E731  as the page asks: encodeURIComponent
    return {"admin": [m(api), m(pay), "/api/security/find?q=api", "/api/security/find?q=payments", "/api/clouds", "/api/my-clouds",
                      f"/api/map/site?id={aws_paris}&view=logical"],
            "user": ["/api/my-clouds"], "kube": kube}


def two_four_d(admin, monkeypatch) -> dict:
    """2.4d: Kubernetes inside the Dependency map. nkp-prod read again with what 2.4d reads (tests/test_2_4d.py): its four nodes are VMs of
    anna (on anna-n1 to anna-n3), Cilium runs on each, a claim waits for a volume. The namespace shop belongs to App developers (the user's
    team), monitoring to Platform team; payments says team=payments, a team the lab does not have."""
    import copy

    from test_2_4c import Stand
    from test_2_4d import NODES, full_cluster

    from itfactory import k8s
    lab = lambda ip: ip.replace("10.68.41.", "10.68.44.")  # noqa: E731  the nodes of the sample lab: 10.68.44.0/24 (10.68.41 is its Storage network)
    data = json.loads(lab(json.dumps(copy.deepcopy(full_cluster()))))
    data["/api/v1/pods"] += [{"metadata": {"namespace": "kube-system", "name": f"cilium-{n[:2]}{i}q8", "ownerReferences": [{"kind": "DaemonSet", "name": "cilium"}]},
                              "spec": {"nodeName": n, "containers": [{"name": "agent", "image": "quay.io/cilium/cilium:v1.16.3"}]},
                              "status": {"phase": "Running", "podIP": lab(ip)}} for i, (n, ip, *_r) in enumerate(NODES) if n != "worker-2"]
    vg = next(x for x in VGS["anna"] if x["name"] == PVC)  # 2.5d: a volume of shop, on a volume group of anna
    data["/api/v1/persistentvolumes"].append({"metadata": {"name": PVC}, "spec": {"storageClassName": "nutanix-volume", "capacity": {"storage": "20Gi"}, "claimRef": {"namespace": "shop", "name": "data-postgres-0"},
                                                                                  "csi": {"driver": "csi.nutanix.com", "volumeHandle": f"NutanixVolumes-{vg['id']}"}}, "status": {"phase": "Bound"}})
    data["/api/v1/persistentvolumeclaims"].append({"metadata": {"namespace": "shop", "name": "data-postgres-0"}, "spec": {"storageClassName": "nutanix-volume", "volumeName": PVC}, "status": {"phase": "Bound"}})
    monkeypatch.setattr(k8s, "http", Stand(data=data))
    els = {e["name"]: e for e in admin.state()["elements"]}
    hosts = {"anna-1": "anna-n1", "anna-2": "anna-n2", "anna-3": "anna-n3"}
    row = sql("SELECT value FROM setting WHERE key = :k", k=f"vms:{els['anna']['id']}")[0]
    vms = json.loads(row[0]) if isinstance(row[0], str) else row[0]
    vms["vms"] += [{"id": f"vm-nkp-prod-{n}", "n": f"nkp-prod-{n}", "p": "ON", "h": "AHV", "cpu": 8, "mem": 32 * GiB, "ips": [lab(ip)], "o": "", "pj": "Default",
                    "subs": [], "cats": ["AppType: Kubernetes", "Environment: Production"], "host": hosts[host], "nics": [], "d": [["scsi.0", 120 * GiB, "default-container", ""], *[["scsi.1", 0, "", *x] for x in VGS_OF.get(n, [])]]}
                   for n, ip, _r, _c, host in NODES]
    sql("UPDATE setting SET value = CAST(:v AS jsonb) WHERE key = :k", k=f"vms:{els['anna']['id']}", v=json.dumps(vms))
    for name, cidr in (("nkp-prod-nodes", "10.68.44.0/26"), ("nkp-prod-lb", "10.68.44.192/26")):
        ok(admin.post("/api/subnets", json={"name": name, "cidr": cidr, "envs": ["Production"], "who": "all"}))
    sid = next(x["id"] for x in ok(admin.get("/api/security/sources"))["sources"] if x["kind"] == "k8s")
    ok(admin.post(f"/api/security/sources/{sid}/read"))
    teams = {x["name"]: x["id"] for x in admin.state()["teams"]}
    ok(admin.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": teams["App developers"]}))
    ok(admin.put("/api/map/k8s/team", json={"id": sid, "ns": "monitoring", "team": teams["Platform team"]}))
    k = f"/api/map/k8s?id={sid}&view="
    dc1 = next(x["id"] for x in admin.state()["places"]["places"] if x["name"] == "DC1")  # the user's team owns a namespace there: the site opens
    return {"admin": [k + "nodes", k + "ns", k + "ns&ns=shop", k + "ns&ns=monitoring", k + "ns&ns=payments", k + "ns&ns=kube-system",
                      "/api/map/find?q=nkp", "/api/map/find?q=shop"],
            "user": [k + "ns", k + "ns&ns=shop", "/api/map/find?q=shop", "/api/map/find?q=nkp",
                     f"/api/map/site?id={dc1}&view=logical"]}


def map_pages(b: Browser) -> list[str]:
    """2.5c: every region, site, rack, component and VM of the map, so that each one opens on its own data in the demo (Alien world too)."""
    st, q = b.state(), urllib.parse.quote
    out = []
    for r in ok(b.get("/api/map/world"))["regions"]:
        out += [f"/api/map/region?id={r['id']}", *(f"/api/map/site?id={x['id']}&view={v}" for x in r["sites"] for v in ("logical", "physical"))]
    out += [f"/api/map/rack?id={x['id']}" for x in (st.get("places") or {}).get("places") or [] if x["kind"] == "rack"]
    refs = [f"c:{e['id']}" for e in st["elements"]] + [f"v:{v['cl']}:{v['id']}" for v in ok(b.get("/api/vms/find?q=10.68"))["vms"]]
    out += [f"/api/map/focus?ref={q(x, safe='')}&depth=1" for x in refs]
    return [x for x in out if b.get(x).status_code == 200]  # what is not this person's is not on their map


def two_six_g(monkeypatch) -> list[str]:
    """2.6g: a Software library with its files and two builds. Gives the addresses to record."""
    from hashlib import sha256

    from itfactory import buildsets, library
    from itfactory.core import put_setting
    from itfactory.tables import LibraryBuild, LibraryFile
    monkeypatch.setattr(library, "disk", lambda: {"ok": True, "why": "", "total": 1000 * 10**9, "free": 588 * 10**9, "used": 412 * 10**9})
    monkeypatch.setattr(library, "there", lambda x: "")
    monkeypatch.setattr(library, "folder", lambda: pathlib.PurePosixPath("/library"))
    at = dt.datetime.now(dt.timezone.utc)
    files = [("oracle", "19c", "LINUX.X64_193000_db_home.zip", 3.06, "Installer", 40, {}), ("oraclegrid", "19c", "LINUX.X64_193000_grid_home.zip", 2.89, "Installer", 40, {}), ("oracle", "19c", "p37960098_190000_Linux-x86-64.zip", 1.7, "Release update", 2, {"release": "19.33", "patch": "37960098"}),
             ("oracle", "19c", "p37641958_190000_Linux-x86-64.zip", 1.7, "Release update", 60, {"release": "19.32", "patch": "37641958"}), ("sqlserver", "2022", "SQLServer2022-KB5041321-x64.exe", .4, "Cumulative update", 9, {"patch": "5041321"}),
             ("windows", "2025", "en-us_windows_server_2025_x64_dvd.iso", 5.6, "ISO", 30, {}), ("virtio", "1.2.4", "Nutanix-VirtIO-1.2.4.iso", .5, "ISO", 30, {}),
             ("postgresql", "18.6", "postgresql-18.6.tar.bz2", .022, "Source", 12, {"sum": "published on ftp.postgresql.org"}), ("mariadb", "11.8.4", "mariadb-11.8.4.tar.gz", .12, "Source", 12, {"sum": "published on archive.mariadb.org"}),
             ("pgvector", "0.8.1", "pgvector-0.8.1.tar.gz", .001, "Source", 12, {"sum": "as first seen on github.com: this project publishes no SHA-256", "first": True}),
             ("etcd", "3.6.14", "etcd-v3.6.14-linux-amd64.tar.gz", .023, "Release file", 12, {"sum": "published on github.com"}), ("rocky", "9.7", "Rocky-9.7-x86_64-dvd.iso", 11.8, "ISO", 20, {"sum": "published on download.rockylinux.org"}),
             ("golden", "rocky97-build v3", "rocky97-build-v3.qcow2", 6.2, "Disk image", 1, {})]
    with db.session() as s:
        s.add_all([LibraryFile(product=p, version=v, name=n, size=int(gb * 10**9), kind=k, sha=sha256(n.encode()).hexdigest(), state="kept", server="it-factory-1", way="fetch" if "sum" in m else "upload", by="alice@lab.test", at=at - dt.timedelta(days=d),
                               platform="Linux x86-64" if p in library.ORACLES else "", meta={"sum": "typed by who uploaded it"} | m) for p, v, n, gb, k, d, m in files])
        put_setting(s, library.KEY, {"proxy": "http://proxy.lab.example:3128", "products": {"oracle": {"groups": ["DB-Admins", "Oracle-DBAs"], "note": library.ORACLE}, "sqlserver": {"groups": ["DB-Admins"], "note": library.MICROSOFT}}})
        ids = []
        for kit, system, vm, state in (("pg18-ha", "ubuntu2404", "pg-build-01.lab.example", "good"), ("pg18", "rocky97", "pg-build-02.lab.example", "failed")):
            text = buildsets.script(kit, system)
            steps = buildsets.steps(text)
            took = {x["k"]: 7 * (i + 1) for i, x in enumerate(steps)} if state == "good" else {x["k"]: 9 for x in steps[:3]}
            out = "== The VM\n  OK    " + buildsets.SYSTEMS[system]["label"] + "\nReady. Nothing was changed.\n\n" + "\n\n".join(f"== {k}, 14:0{i % 10}:00\n  OK    this step is good\n   done in {t} s" for i, (k, t) in enumerate(took.items()))
            after = f"== The final tests of {kit}\n  OK    PostgreSQL: 18.6\n  OK    no database or HA service starts with the VM\nALL GOOD: 18 groups of tests\n"
            m = {"steps": steps, "done": took, "cur": "" if state == "good" else "geo", "phase": "done" if state == "good" else "build", "for": "image", "os": buildsets.SYSTEMS[system]["label"], "cpu": 4, "byName": "Alice Admin"}
            m |= {"after": after, "packed": "x"} if state == "good" else {"why": "Stopped at the step GEOS, PROJ and GDAL. Its log says why.", "key": "x"}
            x = LibraryBuild(kit=kit, system=system, vm=vm, state=state, by="alice@lab.test", at=at - dt.timedelta(hours=3), done=at, script=text, log=out, meta=m,
                             runbook=buildsets.runbook(kit, system, text, out, after, took, {"day": f"{at:%-d %B %Y}", "host": vm, "system": m["os"], "by": "Alice Admin", "cpu": 4, "for": "image"}) if state == "good" else "")
            s.add(x)
            s.flush()
            ids.append(x.id)
        s.commit()
    return ["/api/library", "/api/admin/library"] + [f"/api/library/sets/{k}/{y}" for k in buildsets.KITS for y in buildsets.SYSTEMS] + [f"/api/library/builds/{i}" for i in ids]


def two_six_j(admin, monkeypatch) -> list[str]:
    """2.6j: the DevOps tools of the sample lab, as their readings leave them, and the command line tools of the library. No icon: IT Factory ships none."""
    from hashlib import sha256

    from itfactory.tables import DevopsTool, LibraryFile
    at = dt.datetime.now(dt.timezone.utc)
    ago = lambda **k: (at - dt.timedelta(**k)).isoformat(timespec="seconds")  # noqa: E731
    acc = {n: ok(admin.post("/api/accounts", json={"name": n, "use": u, "desc": d, "passwords": {"": "Demo-Tools-Passw0rd-" + n}}))["id"]
           for n, u, d in (("admin", "AWX awx-1", "The local admin of AWX"), ("svc-itf-awx", "", "Reads AWX, role Auditor"))}
    cert = lambda days: {"until": (at.date() + dt.timedelta(days=days)).isoformat(), "issuer": "Lab Sub CA"}  # noqa: E731
    jobs = [("Patch Rocky Linux", "successful", 1, 361, "paul"), ("Install the monitoring agent", "failed", 22, 148, "alice"), ("Renew the web certificates", "successful", 50, 95, ""),
            ("Patch Rocky Linux", "successful", 74, 352, "paul")]
    awx = {"ver": "24.6.1", "cert": cert(72), "facts": [["Job templates", "4"], ["Hosts", "42"]], "lists": {
        "templates": [{"id": i, "name": n, "desc": d, "on": on, "st": st, "at": ago(hours=h) if h else ""} for i, n, d, on, st, h in (
            (12, "Patch Rocky Linux", "Security updates, one host at a time", "Lab servers", "successful", 1), (9, "Install the monitoring agent", "", "Lab servers", "failed", 22),
            (14, "Renew the web certificates", "", "Web", "successful", 50), (15, "Reboot a cluster of servers", "", "Production", "never updated", 0))],
        "jobs": [{"id": 880 - i, "name": n, "st": st, "at": ago(hours=h), "s": s, "by": by} for i, (n, st, h, s, by) in enumerate(jobs)]}}
    tools = [("awx", "AWX", "awx-1.lab.example", "up", awx, {"reader": acc["svc-itf-awx"], "acc": acc["admin"], "about": "The playbooks of the Linux team"}),
             ("gitlab", "GitLab", "gitlab.lab.example", "up", {"ver": "18.7.0", "cert": cert(23), "facts": [["Projects this token sees", "37"]]}, {"sso": True}),
             ("github", "GitHub", "github.com/lab-example", "link", {}, {}), ("jenkins", "Jenkins", "jenkins.lab.example", "up", {"ver": "2.528.3", "cert": cert(200)}, {}),
             ("harbor", "Harbor", "registry-01.lab.example", "up", {"ver": "2.14.1", "cert": cert(310), "facts": [["Projects", "6"], ["Repositories", "210"], ["Its disk", "71 % used"]]}, {"sso": True}),
             ("nexus", "Nexus", "nexus.lab.example", "down", {"ver": "3.97.0", "cert": cert(120), "why": "It does not answer.", "since": ago(hours=2)}, {}),
             ("argocd", "Argo CD", "argocd.lab.example", "up", {"ver": "3.2.1", "cert": cert(88)}, {"sso": True}), ("grafana", "Grafana", "grafana.lab.example", "up", {"ver": "12.3.0", "cert": cert(88)}, {"sso": True}),
             ("vault", "OpenBao", "vault.lab.example:8200", "warn", {"ver": "2.4.1", "cert": cert(88), "why": "Sealed: nobody reads a secret until it is opened again."}, {})]
    with db.session() as s:
        for k, n, u, st, r, more in tools:
            s.add(DevopsTool(id=f"demo-{k}"[:32], key=k, name=n, url="https://" + u, about=more.get("about", ""), el="", reader=more.get("reader", ""), env="", acc=more.get("acc", ""), sso=more.get("sso", False), on=st != "link",
                             groups=["*"], read={"st": st, "at": at.isoformat(timespec="seconds"), "why": ""} | r if st != "link" else {}, at=at, by="alice@lab.test"))
        s.add_all([LibraryFile(product=p, version=v, name=n, size=int(mb * 10**6), kind="Program", sha=sha256(n.encode()).hexdigest(), state="kept", server="it-factory-1", way="fetch", by="alice@lab.test", at=at - dt.timedelta(days=1),
                               platform="Linux x86-64", meta={"sum": "published on " + h})
                   for p, v, n, mb, h in (("opentofu", "1.11.2", "tofu_1.11.2_linux_amd64.zip", 27, "github.com"), ("terraform", "1.14.3", "terraform_1.14.3_linux_amd64.zip", 29, "releases.hashicorp.com"),
                                          ("kubectl", "1.35.0", "kubectl-1.35.0", 58, "dl.k8s.io"))])
        s.commit()
    from itfactory import libfetch, libversions
    some = {"postgresql": "19.0 18.7 18.6 18.4 18.3 17.12 17.11 17.10 16.16 15.20", "mysql": "9.7.4 9.7.2 8.4.10 8.4.9 8.4.5 8.0.46 8.0.45 8.0.43 8.0.42", "mariadb": "12.3.4 11.8.10 11.8.4 11.4.12 10.11.20 10.11.19",
            "mongodb": "9.0.9 8.0.36 8.0.34 7.0.46 7.0.45 6.0.27", "pgvector": "1.0.0 0.8.7 0.8.1", "postgis/PostGIS": "3.7.0 3.6.5 3.6.1", "patroni": "5.0.0 4.1.6 4.1.5 4.0.5", "rocky": "10.3 10.2 9.9 9.8 9.7"}
    monkeypatch.setattr(libversions, "there", lambda s, name: (some.get(name, "").split(), ""))
    from urllib.parse import quote
    vs = [f"/api/library/versions/{k}?what={quote(what, safe='')}" for k, xs in libfetch.KNOWN.items() for what, _, _ in xs]
    return [*vs, "/api/devops", "/api/icons"] + [f"/api/devops/demo-{k}" for k, *_ in tools]


def two_six_k(admin, user, monkeypatch) -> tuple[dict, dict]:
    """2.6k: the DNS records of the sample Active Directory, compared with Network; and the journal of two projects."""
    from fakedns import play

    from itfactory import adrecords
    from itfactory.tables import Directory, ProjectNote, Subnet
    dom, net = "emeagso2026.local", "10.68.40"
    ad = play(monkeypatch, adrecords, domain=dom, net=net)
    monkeypatch.setattr(adrecords, "_alive", lambda ips: {i: i == f"{net}.63" for i in ips})
    monkeypatch.setattr(adrecords, "servers", lambda s, d, n: [("dc1", f"{net}.10"), ("dc2", f"{net}.12")])
    for n, ip, back in (("gitlab", "20", ""), ("harbor", "21", ""), ("web01", "61", ""), ("web02", "62", None), ("wiki", "63", ""), ("db01", "31", f"db-old.{dom}"), ("old-print", "50", ""), ("test-k8s-04", "77", ""),
                        ("app11", "90", ""), ("app12", "91", ""), ("mon01", "35", "")):
        ad.host(n, f"{net}.{ip}", back)
    ad.host("pve", "10.68.50.60")
    ad.host("app07", "198.51.100.7")
    ad.site("10.68.80.0/24", "Lyon", "Lyon offices")
    ad.site("10.68.50.0/24", "Paris")
    ad.computer("old-print", last=134_067_000_000_000_000)
    now = dt.datetime.now(dt.timezone.utc)
    with db.session() as s:
        d = s.get(Directory, DIR)
        was = d.config
        d.config = {"servers": [f"dc1.{dom}"], "enc": "LDAPS"}
        sub = next(x for x in s.query(Subnet) if x.cidr == f"{net}.0/24")
        sid, seen = sub.id, sub.scan
        sub.scan = {"at": (now - dt.timedelta(days=41)).isoformat(), "results": [{"ip": f"{net}.50"}]}
        s.commit()
    for ip, host, fn in ((f"{net}.31", "db-01", "Database"), (f"{net}.61", "web01", "Web"), (f"{net}.62", "web02", "Web")):
        ok(admin.put(f"/api/subnets/{sid}/ips", json={"ip": ip, "fqdn": f"{host}.{dom}", "fn": fn}))
    ok(admin.post(f"/api/addns/{DIR}/read"))
    with db.session() as s:
        s.get(Subnet, sid).scan = {"at": now.isoformat(), "results": [{"ip": f"{net}.{x}"} for x in (10, 20, 21, 61, 62, 63, 31, 35, 77, 90, 91)]}
        s.commit()
    acc = ok(admin.post("/api/accounts", json={"name": "svc-dns", "desc": "Writes the DNS records of the lab", "passwords": {"": "Demo-Dns-Passw0rd-1"}}))["id"]
    ok(admin.put(f"/api/addns/{DIR}", json={"form": {"acc": acc, "auto": False}}))
    base = {"dir": DIR, "back": True, "net": True}
    look = lambda **f: ok(admin.post("/api/addns/look", json={"form": base | f}))  # noqa: E731
    out = {"change": look(kind="change", rows=[f"web02.{dom}|{net}.62"], fqdn=f"web02.{dom}", ip=f"{net}.70"), "add": look(kind="add", fqdn=f"web03.{dom}", ip=f"{net}.71"),
           "remove": look(kind="remove", rows=[f"old-print.{dom}|{net}.50", f"test-k8s-04.{dom}|{net}.77", f"wiki.{dom}|{net}.63"])}
    x = ok(admin.post("/api/addns/changes", json={"form": base | {"kind": "change", "rows": [f"harbor.{dom}|{net}.21"], "fqdn": f"registry.{dom}", "ip": f"{net}.21", "net": False, "why": "The registry has its own name"}}))
    with db.session() as s:
        from itfactory.tables import DnsChange
        c = s.get(DnsChange, x["id"])
        c.doc = c.doc | {"ask": [{"n": "dc1", "ok": True, "say": "up to date"}, {"n": "dc2", "ok": True, "say": "up to date"}]}
        s.commit()
    out["written"], out["check"] = ok(admin.get(f"/api/addns/changes/{x['id']}")), ok(admin.post(f"/api/addns/{DIR}/check"))
    got = record(admin, ["/api/addns", f"/api/addns/{DIR}/network", f"/api/addns/changes/{x['id']}"])
    with db.session() as s:
        s.get(Directory, DIR).config = was
        s.get(Subnet, sid).scan = seen
        ps = {p["title"]: p["id"] for p in admin.state()["projects"]}
        first, more = ps["Renew the Harbor certificate"], next(v for k, v in ps.items() if k != "Renew the Harbor certificate") if len(ps) > 1 else None
        today = dt.date.today()
        day = lambda n: today + dt.timedelta(days=n)  # noqa: E731
        ago = lambda d, h: now - dt.timedelta(days=d, hours=h)  # noqa: E731
        alice, bob = "alice@lab.test", "bob@lab.test"
        for pid, by, kind, text, at, extra in (
            (first, alice, "done", "New certificate asked, signed by the lab CA", ago(0, 0), {}), (first, alice, "plan", "Install the certificate at 08:00", ago(0, 0), {"day": day(1)}),
            (first, alice, "plan", "Pull an image from each cluster, to check", ago(0, 0), {"day": day(1)}), (first, bob, "ticket", "Port 12 of the switch goes down during the copy.", ago(3, 1), {"party": "Network team", "num": "4711", "url": "https://tickets.lab.example/4711"}),
            (first, alice, "works", "The pulls work from both clusters again", ago(1, 2), {}), (first, bob, "problem", "One worker still trusts the old certificate", ago(2, 3), {}),
            (more, bob, "problem", "Waiting for the approval of the change board", ago(9, 1), {})):
            if pid:
                s.add(ProjectNote(project_id=pid, by=by, kind=kind, text=text, at=at, party=extra.get("party", ""), num=extra.get("num", ""), url=extra.get("url", ""), day=extra.get("day")))
        s.commit()
    return got, out


def two_seven_a(admin) -> list[str]:
    """2.7a: accounts linked to an application, a database and a whole environment; the things whose card Access has a line, for the recordings."""
    st = admin.state()
    els, teams = {e["name"]: e["id"] for e in st["elements"]}, {t["name"]: t["id"] for t in st["teams"]}
    some = next(iter(teams.values()), "")
    app = next(e for e in st["elements"] if e["kind"] == "Application" and e["meta"].get("src", {}).get("app") == "Web")
    web = [ok(admin.post("/api/servers", json={"f": f"web-0{n}.emeagso2026.local", "ip": f"10.68.50.1{n}", "env": "Production", "cats": []}))["id"] for n in (1, 2)]
    rows = [("svc-orders", "Runs the orders site", {"els": [app["id"]]}), ("orders_app", "The user of the site in the database", {"els": [els["orders-prod"]]}),
            ("deploy", "Linux, installs the new versions", {"srv": web}), ("postgres", "Administrator", {"use": "PostgreSQL orders-prod", "approval": {"by": some, "max": 4}}),
            ("svc-monitor", "Monitoring, read only", {"envs": ["Production", "Staging"]})]
    for name, desc, more in rows:
        ok(admin.post("/api/accounts", json={"name": name, "desc": desc, "passwords": {"": "Demo-Access-Passw0rd-" + name}, **more}))
    ok(admin.post(f"/api/accounts/{next(a['id'] for a in st['accounts'] if a['name'] == 'svc-backup')}/add", json={"env": "Production"}))
    st = admin.state()
    with db.session() as s:
        vms = [r for kept in vmlists.every(s).values() for r, _v in kept.rows]
    return ["c:" + e["id"] for e in st["elements"]] + ["s:" + x["id"] for x in st["servers"]] + ["e:" + e for e in st["envNames"]] + vms


def nkp_lab(admin, monkeypatch) -> list[str]:
    """2.7a: a management cluster of NKP with three others: nkp-prod, read since 2.4c, nkp-edge with a node that does not answer, nkp-staging."""
    import fakenkp

    from itfactory import k8s, nkp
    prod = k8s.http  # the stand-in of nkp-prod (two_four_d)
    dom, lab = "emeagso2026.local", lambda x: x.replace("198.51.100.", "10.68.45.").replace("192.0.2.", "10.68.45.1").replace("lab.example", dom)
    lay = {"nkp-mgmt": ("default", "2.19.0", "1.36.2", f"nkp-mgmt-api.{dom}", ("10.68.45.101", "10.68.45.110"), "k8s-mgmt", "k8s-mgmt", [("md-0", 4, None, None)], 10, "vortigern"),
           "nkp-prod": ("app-owners", "2.18.0", "1.31.4", f"nkp-prod-api.{dom}", ("10.68.44.200", "10.68.44.209"), "Default", "default-container", [("general", 2, None, None), ("batch", None, 1, 5)], 30, "anna"),
           "nkp-edge": ("platform", "2.18.0", "1.35.0", "10.68.45.140", ("10.68.45.141", "10.68.45.142"), "k8s-edge", "k8s-edge", [("md-0", 3, None, None)], 50, "vortigern"),
           "nkp-staging": ("app-owners", "2.19.0", "1.36.2", "10.68.45.160", ("10.68.45.161", "10.68.45.165"), "k8s-stg", "k8s-stg", [("md-0", 3, None, None)], 70, "vortigern")}
    monkeypatch.setattr(fakenkp, "LAB", lay)
    monkeypatch.setattr(fakenkp, "CONTROL", {"nkp-staging": 1, "nkp-prod": 1})
    was = fakenkp.names
    monkeypatch.setattr(fakenkp, "names", lambda n: [("cp-1", "cp", "10.68.44.10"), ("worker-1", "general", "10.68.44.11"), ("worker-2", "general", "10.68.44.12"), ("worker-3", "batch", "10.68.44.13")]
                        if n == "nkp-prod" else [(x, p, lab(i)) for x, p, i in was(n)])
    fake = fakenkp.Nkp()
    sick = next(m for m in fake.machines("nkp-edge") if m["status"]["nodeRef"]["name"] == "nkp-edge-md-0-2")
    sick["status"]["conditions"][0] |= {"status": "Unknown", "message": "Kubelet stopped posting node status", "lastTransitionTime": (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=12)).isoformat(timespec="seconds")}
    monkeypatch.setattr(k8s, "http", lambda method, url, *a, **k: (prod if "nkp-prod-api" in url else fake)(method, url, *a, **k))
    ok(admin.post("/api/security/k8s", json={"name": "nkp-mgmt", "url": f"https://nkp-mgmt-api.{dom}:6443", "ca": "", "token": fakenkp.TOKEN}))
    ok(admin.post("/api/kubernetes/read", json={}))
    nkp.read_live()
    anna = next(e["id"] for e in admin.state()["elements"] if e["name"] == "anna")
    return ["/api/kubernetes", *(f"/api/clusters/{anna}/vms/vm-nkp-prod-{n}" for n in ("cp-1", "worker-1", "worker-2", "worker-3"))] + [f"/api/kubernetes/one?ref={urllib.parse.quote(r['id'], safe='')}" for r in ok(admin.get("/api/kubernetes"))["rows"]]


def registry_lab(admin, monkeypatch, tmp_path) -> list[str]:
    """2.7b: the container registry of the sample lab: one NKP version, copies from Docker Hub, the images of a team. No password is recorded."""
    import fakeimages

    from itfactory import registry
    from itfactory.core import get_setting, put_setting
    conf = tmp_path / "registryconf"
    conf.mkdir()
    (conf / "on").touch()
    monkeypatch.setattr(config, "REGISTRY_CONF", str(conf))
    monkeypatch.setattr(registry, "WAIT", 0)
    monkeypatch.setattr(registry, "disk", lambda: {"total": 1000 * 10**9, "free": 588 * 10**9, "used": 412 * 10**9})
    fake = fakeimages.Images(tmp_path / "sent")
    monkeypatch.setattr(registry, "http", fake)
    loaded = {"platform": [f"mesosphere/platform-{n}:v2.19.0" for n in range(142)], "apps": [f"mesosphere/application-{n}:v2.19.0" for n in range(204)]}
    fake.have |= {x: 1 for xs in loaded.values() for x in xs} | {"library/nginx:1.29": 1, "library/redis:8.2": 1, "shop/web:4.7.0": 1, "shop/web:4.6.2": 1}
    with db.session() as s:
        if not get_setting(s, "tls", {}).get("cert"):
            from itfactory import pki
            from itfactory.routes.settings import put_tls
            put_tls(s, *pki.self_signed("it-factory.lab.example"), False)
            s.flush()
        registry.write(s)
        registry.keep_version(s, "own", "2.19.0", {"images": loaded, "size": 38 * 10**9, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "by": "alice", "name": "Alice Admin", "ok": True})
        put_setting(s, "registryworks", {"ok": True, "why": "", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")})
        s.commit()
    with db.session() as s:
        registry.count(s)
        s.commit()
    ok(admin.put("/api/admin/library/registry/rbac", json={"form": {"rows": [{"group": "Network", "folder": "shop", "del": True}]}}))
    return ["/api/library/images", "/api/admin/library/registry", "/api/admin/kubernetes", "/api/kubernetes/changes"]


def machines_lab(admin, monkeypatch, tmp_path) -> list[str]:
    """2.7d: two machines for nkp (no SSH here: their rows say what the last look found), the usual choices, and what the form of a new cluster finds in
    Prism Central. No key of a machine is recorded: it is sealed in its row and never sent."""
    import contextlib

    from itfactory import nkpbox, nkpcli, nkpform
    from itfactory.tables import Element, NkpMachine
    (tmp_path / "nkp" / "2.19.0").mkdir(parents=True)  # the program of one version, as a server keeps it
    (tmp_path / "nkp" / "2.19.0" / "nkp").write_text("")
    monkeypatch.setattr(nkpcli, "folder", lambda v="": tmp_path / "nkp" / v)
    now = dt.datetime.now(dt.timezone.utc)
    at = lambda h: (now - dt.timedelta(hours=h)).isoformat(timespec="minutes")  # noqa: E731
    look = {"system": "Rocky Linux 9.7", "cpu": 4, "mem": 8 * 1024**3, "disk": 212 * 10**9, "disk2": 300 * 10**9, "tool": "podman", "toolv": "5.4.0"}
    with db.session() as s:
        pcs = {e.name: e.id for e in s.scalars(select(Element).where(Element.kind == "Prism Central"))}
        one = sorted(pcs)[0]
        for i, (name, host, mine, ran) in enumerate([
                ("nkp-tools-01", "10.68.40.71", [], [{"at": at(20), "t": "NKP 2.19.0 to the registry", "ok": True, "say": "346 images sent"}]),
                ("nkp-tools-02", "10.68.40.72", [pcs[one]], [{"at": at(30), "t": "First cluster of NKP: nkp-old", "ok": False, "say": "nkp stopped: no address answers for the API"}])]):
            m = NkpMachine(id=f"{i + 1:x}" * 16, name=name, host=host, port=22, user=nkpbox.USER, fp="SHA256:" + "demo" * 10 + "abc", key="", pcs=mine, st="ready", by="alice",
                           meta={"look": look, "progs": {"2.19.0": {"sha": "0" * 64}}, "seen": at(0), "ran": ran, "lines": [], "steps": []})
            s.add(m)
            s.flush()
            if i == 1:
                nkpbox.take(s, m.id, "demo", "NKP 2.19.0 to the registry")
        s.commit()
    ok(admin.put("/api/admin/kubernetes/usual", json={"clusters": {}, "lb": 10}))
    sid = ok(admin.post("/api/subnets", json={"name": "k8s-nodes", "cidr": "10.68.45.0/24", "envs": ["Staging"], "who": "all"}))["id"]
    with db.session() as s:  # its pool, as the reading of Prism Central writes it: the form proposes fixed addresses beside it
        from itfactory.tables import Subnet, new_id as nid
        cl = s.scalars(select(Element).where(Element.name == "vortigern")).first()
        s.get(Subnet, sid).gw = "10.68.45.1"
        s.get(Subnet, sid).ranges = [{"id": nid(), "type": "ipam", "from": "10.68.45.20", "to": "10.68.45.99", "note": "IPAM pool of Prism on vortigern", "el": cl.id}]
        s.commit()

    class Pc:
        def get(self, method, path, *a):
            if "categories" in path:
                return 200, {"data": [{"extId": "c-219", "key": "NKPImage", "value": "2.19.0"}]}, {}
            if "clusters" in path:
                return 200, {"data": []}, {}
            return 200, {"data": [{"extId": "i1", "name": "nkp-rocky-9.8-release-cis-1.36.2-20260914011927.qcow2", "type": "DISK_IMAGE", "categoryExtIds": ["c-219"]},
                                  {"extId": "i2", "name": "nkp-ubuntu-24.04-1.36.2-20260914011927.qcow2", "type": "DISK_IMAGE"},
                                  {"extId": "i3", "name": "nkp-rocky-9.7-release-cis-1.35.0-20260504011927.qcow2", "type": "DISK_IMAGE"}]}, {}

    monkeypatch.setattr(nkpform, "reader", contextlib.contextmanager(lambda s, e: (yield Pc().get)))
    from itfactory import nkpmake
    real = nkpmake.choices

    def with_clusters(c, kind, ref=""):  # the first lab of the demo has not read its clusters: the two of the NKP pages, for the form of a new cluster
        got = real(c, kind, ref)
        if kind != "upgrade" and got["pcs"] and not got["pcs"][0]["clusters"]:
            got["pcs"][0]["clusters"] = [{"name": n, "boxes": boxes, "subnets": ["k8s-nodes", "k8s-lab"], "projects": projects}
                                         for n, boxes, projects in (("anna", ["default-container"], ["Default"]), ("vortigern", ["k8s-stg", "k8s-mgmt", "k8s-edge"], ["k8s-stg", "k8s-mgmt", "k8s-edge"]))]
        return got

    monkeypatch.setattr(nkpmake, "choices", with_clusters)
    ch = ok(admin.get("/api/kubernetes/choices?kind=cluster"))
    out = ["/api/admin/nkp-machines", "/api/admin/kubernetes/usual", "/api/kubernetes/choices?kind=cluster", "/api/kubernetes/choices?kind=first",
           f"/api/kubernetes/found?kind=cluster&pc={ch['pcs'][0]['id']}&pe=vortigern&boss={ch['bosses'][0]['id']}&version=&subnet=&n=7"]
    got = [admin.get(x) for x in out]
    assert [r.status_code for r in got] == [200] * len(out), [r.status_code for r in got]
    assert got[-1].json()["pick"] and got[-1].json()["net"]["api"], got[-1].json()
    return out


def access_answers(b: Browser, refs: list[str]) -> dict:
    """What the card Access of each thing answers this person, when it has a line."""
    got = {}
    for ref in refs:
        r = b.get("/api/access", params={"of": ref})
        if r.status_code == 200 and r.json()["n"]:
            got[ref] = r.json()
    return {"ACCESS": {"status": 200, "body": got}}


def test_make_demo(admin, user, carol, maint, monkeypatch, tmp_path):
    monkeypatch.setattr(tasks, "me", lambda: "it-factory-1")  # the server of the sample lab, whatever the name of this machine
    monkeypatch.setattr(prismnet, "INLINE", True)
    monkeypatch.setattr(prismnet, "sleep", lambda s: None)
    monkeypatch.setattr(prismnet, "_http", FakePrism({"anna", "vortigern"}))
    monkeypatch.setattr(web, "check_target", lambda url: None)  # the sample names are not in any DNS
    lab = cd.FakeLab()  # 2.2: the Foundation VM, Prism Element, the BMCs, stand-ins under the names of the lab
    names = [("foundation01.emeagso2026.local", "foundation01.lab.test"), ("naboo.emeagso2026.local", "naboo.lab.test"), ("https://pc-workload1.emeagso2026.local:9440", cd.PC_URL)]
    def renamed(c, m, url, auth, body=None, headers=None):
        for x, y in names:
            url = url.replace(x, y)
        return lab(c, m, url, auth, body, headers)
    monkeypatch.setattr(deploycl, "_http", renamed)
    for k, v in (("INLINE", True), ("sleep", lambda s: None), ("peer_pem", lab.pem), ("probe", lab.probe), ("ssh", lab.ssh), ("_target", lambda url, http_ok=False: None)):
        monkeypatch.setattr(deploycl, k, v)
    ids = seed(admin, user, carol)
    addons(maint, tmp_path, monkeypatch)  # 2.3: Add-ons is a page of the Maintenance view
    vm_pages = inventory(admin) + ["/api/traffic", "/api/vms/find?q=web", "/api/vms/find?q=10.68"]  # 10.68: every VM, filtered in the browser
    vm_pages += [f"/api/vms?q=&by={by}&page=1" for by in ("", "subnet", "system", "project", "owner")]  # 2.6a: Network, VMs, All clusters
    more = [f"/api/clusters/{c}/{w}" for c in ids["clusters"] for w in ("vms", "vgs")] + [f"/api/subnets/{s}/scan" for s in ids["subnets"]] + [f"/api/bookings/{ids['booked']}/run"] + vm_pages
    two_three(admin, maint)
    c23 = two_three_c(admin, maint)
    c24 = two_four_a(admin)
    c24b = two_four_b(monkeypatch, tmp_path)
    c24c = two_four_c(admin, user, monkeypatch)
    c24d = two_four_d(admin, monkeypatch)
    c25e = two_five_e(admin, monkeypatch)
    adm = GETS_ADMIN + more + [f"/api/demands/{ids['ask']}/subnets"] + c23["admin"] + c24["admin"] + c24c["admin"] + c24d["admin"] + c25e
    adm += map_pages(admin)
    places, nets = gone_nets(admin)  # 2.5d
    adm += places + [f"/api/components/{e['id']}/ndb" for e in admin.state()["elements"] if e["name"] == "ndb-prod"] + ["/api/map/find?q=orders", "/api/map/find?q=invoices"]
    two_five_f(monkeypatch, tmp_path)
    adm += two_six_g(monkeypatch)
    adm += two_six_j(admin, monkeypatch)
    dns, dns_looks = two_six_k(admin, user, monkeypatch)
    refs = two_seven_a(admin)
    adm += nkp_lab(admin, monkeypatch) + registry_lab(admin, monkeypatch, tmp_path)
    adm += machines_lab(admin, monkeypatch, tmp_path)
    data = {"admin": record(admin, adm) | directory_answers(ids["dir"]),
            "user": record(user, GETS_USER + more + c23["user"] + c24["user"] + c24c["user"] + c24d["user"] + ["/api/map/apps"] + map_pages(user)) | c24c["kube"],
            "maint": record(maint, adm + GETS_MAINT + c23["maint"] + c24b["maint"]) | directory_answers(ids["dir"])}
    OUT.mkdir(exist_ok=True)
    at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for role in ("admin", "maint"):
        data[role]["LOOKNET"] = {"status": 200, "body": nets}
        data[role] |= dns | {"ADDNS": {"status": 200, "body": dns_looks}}  # 2.6k
    for role, b in (("admin", admin), ("user", user), ("maint", maint)):
        data[role] |= access_answers(b, refs)  # 2.7a
    for role, rec in data.items():
        body = rec.get("GET /api/state", {}).get("body") or {}
        if body.get("db"):  # the database of the tests, whatever its name here: the demo shows the built-in one of a server
            body["db"] = {"host": "db", "kind": "Built in, on Docker", "name": "itfactory", "port": "5432"}
        # the test client signs in from "testclient": a lab address reads better
        text = json.dumps({"_recorded": at, **rec}, ensure_ascii=False, sort_keys=True, indent=0).replace('"testclient"', '"10.68.40.50"')
        assert "strongbox" not in text.lower() and "adminbox" not in text.lower(), f"an old name is in the {role} recording"
        for secret in ("Demo-Runner-Passw0rd-1", "Demo-Harbor-Passw0rd-2", "Demo-Backup-Passw0rd-3", "Demo-Viewer-Passw0rd-4", cd.IPMI_PW, cd.FC_PW, lab.pe_pw,
                       "Demo-Cloud-Passw0rd", "Demo-Access-Passw0rd", "Demo-Nsx-Passw0rd", "client-key-data: LS0t", "stand-in-service-account-token"):  # 2.4c: no cloud password, no kubeconfig key, no token
            assert secret not in text, f"a password of the sample vault is in the {role} recording"
        (OUT / f"{role}.json").write_text(text + "\n", encoding="utf-8")
    bad = [f"{role}: {k} answered {v['status']}" for role, rec in data.items() for k, v in rec.items() if v["status"] != 200]
    assert not bad, bad


# ---------- 2.5a: IT operations, on the stand-in Prism Centrals of tests/fakepc.py

def _looks(admin, ids: dict) -> tuple[dict, list]:
    """What each operation would write, for the choices a visitor of the demo makes: {operation: {key of its choices: answer}}; and all there is to delete.

    The keys are those of lookKey in frontend/src/demo-shim.ts; the first one is the example shown for any other choice.
    """
    from itertools import combinations, product

    from fakepc import TIB, u

    look = lambda op, body: ok(admin.post("/api/itops/look", json={"op": op, **body}))  # noqa: E731
    ref = lambda n, cl="anna": f"v:{ids[cl]}:{u('vm ' + n)}"  # noqa: E731
    out: dict = {}
    d = ok(admin.get("/api/itops/names"))
    rows = [r for r in d["subnets"] if r["differs"]]
    picks = [[{"pc": x["pc"], "id": x["id"], "new": r["keep"]} for xs in r["cells"].values() for x in xs if x["name"] != r["keep"]] for r in rows]
    out["names"] = {",".join(sorted(x["id"] for p in some for x in p)): look("names", {"pick": [x for p in some for x in p]}) for n in range(1, len(rows) + 1) for some in combinations(picks, n)}
    miss = next((m["cl"], b["name"]) for b in d["containers"] for m in b["missing"])
    here = max((b for b in d["containers"] if list(b["cells"]) == [miss[0]]), key=lambda b: b["cells"][miss[0]]["vms"])
    flag = lambda b: "true" if b else "false"  # noqa: E731  as JavaScript writes them
    out["ctrmove"] = {",".join(map(flag, (only, leave, del_))): look("ctrmove", {"cl": miss[0], "id": here["cells"][miss[0]]["id"], "new": miss[1], "only": only, "leave": leave, "del": del_})
                      for only, leave, del_ in ((False, False, True), (False, False, False), (False, True, False), (False, True, True), (True, False, True), (True, False, False))}
    two = [ids["anna"], ids["vortirgen"]]
    net = {"name": "shop", "vlan": "146", "cidr": "10.68.46.0/24", "gw": "10.68.46.1", "ipam": True, "stretched": True, "who": "admins", "dns": [], "domain": ""}
    vs1 = [{"cl": two[0], "vs": u("vs1 anna"), "from": "10.68.46.10", "to": "10.68.46.131"}, {"cl": two[1], "vs": u("vs1 vortirgen"), "from": "10.68.46.132", "to": "10.68.46.253"}]
    out["subnet"] = {"": look("subnet", {**net, "clusters": vs1}),  # 2.5d: with IPAM; without, on vCenter too; for VPCs
                     "plain": look("subnet", {**net, "ipam": False, "cidr": "", "gw": "", "clusters": [{k: x[k] for k in ("cl", "vs")} for x in vs1] +
                                              [{"cl": ids["angharad"], "vs": "distributed|dvs-prod"}, {"cl": ids["vsphere-dmz"], "vs": "standard|vSwitch0"}]}),
                     "ext": look("subnet", {**net, "ext": True, "nat": True, "clusters": vs1[:1]})}
    idle = ok(admin.get("/api/itops/unused"))["rows"]
    out["clean"] = {r["id"]: look("clean", {"items": [{k: r[k] for k in ("what", "pc", "id")}], "net": []}) for r in idle}  # 2.5d: several are put together in the browser
    owned = [r for r in idle if r["owner"]["key"]]  # 2.5g: Clean up asks the owners first; the demo shows their answers waiting
    if owned:
        ok(admin.post("/api/itops/unused/ask", json={"keys": [cleanask.key(r) for r in owned]}))
    out["container"] = {"": look("container", {"name": "shop-data", "clusters": two, "set": {"rf": 2, "comp": True, "delay": 0, "dedup": "OFF", "ec": "OFF", "adv": 5 * TIB, "res": 0}})}
    vms = [{"ref": ref(n), "tier": t} for n, t in (("pay-web-01", "Web"), ("pay-web-02", "Web"), ("pay-app-01", "App"), ("pay-db-01", "DB"))]
    peek = look("policy", {"peek": True, "pc": ids["pc-anna"], "vms": vms})
    rules = [{k: r[k] for k in ("dir", "tier", "far", "ip", "proto", "port")} for r in peek["rules"] if r["on"]]
    out["policy"] = {"": look("policy", {"name": "app-payroll", "value": "Payroll", "pc": ids["pc-anna"], "also": [ids["pc-vortirgen"]], "vms": vms, "rules": rules, "within": "ALLOW", "out": "ticked", "mode": "MONITOR"}), "peek": peek}
    copies = {"name": "pp-payroll", "vms": [v["ref"] for v in vms], "to": two[1], "own": True, "cat": "", "rpo": 3600, "type": "CRASH_CONSISTENT", "keep": 24, "toKeep": 48}
    out["protect"] = {f"{flag(on)},{flag(tests)}": look("protect", {**copies, "plan": {"on": on, "name": "rp-payroll", "order": "tier", "tests": tests}}) for on, tests in ((True, True), (True, False), (False, True), (False, False))}
    lists = ok(admin.get("/api/itops/lists"))
    crm = [p["id"] for p in lists["policies"] if p["name"] == "app-crm"]
    first = look("enforce", {"policy": crm, "answers": []})
    keys = [x["key"] for x in first["flows"]]
    out["enforce"] = {"": first}
    for said in product(("", "allow", "cut"), repeat=len(keys)):
        ans = [{"key": k, "do": a} for k, a in zip(keys, said, strict=True) if a]
        out["enforce"][",".join(sorted(f"{a['key']}={a['do']}" for a in ans))] = look("enforce", {"policy": crm, "answers": ans})
    old = [r for r in ok(admin.get("/api/itops/vms?q=web-old"))["rows"]]
    out["out"] = {}
    for some in ([old[0], old[1]], [old[0]], [old[1]]):
        for kinds in (("pp", "plan"), ("plan",), ("pp",), ("sec",), ("sec", "pp", "plan")):
            take = [{"ref": v["ref"], **{k: [x["id"] for x in v[k]] if k in kinds else [] for k in ("sec", "pp", "plan")}} for v in some]
            out["out"][" ".join(sorted(x["ref"] + ":" + ",".join(sorted(x["sec"] + x["pp"] + x["plan"])) for x in take))] = look("out", {"out": take})
    out["delete"] = {}
    kinds = {"subnet": "subnets", "policy": "policies", "protect": "protections", "plan": "plans", "category": "categories"}
    items = [("container", c["name"], b["name"], c["pc"], b["id"]) for c in lists["clusters"] for b in c["boxes"]]
    items += [(w, "", x["name"], x["pc"], x.get("ext") or x["id"]) for w, k in kinds.items() for x in lists[k][:60]]
    return out, items


def two_seven_e(w, u) -> None:
    """2.7e: on the first stand-in Prism Central, a file server with its shares, an object store with its buckets, and the system users it lists."""
    from fakepc import P1
    from test_2_7e_nas import fill

    fill(w)
    pc = w.pcs[P1]
    cl = next(iter(pc.db["clusters"].values()))["extId"]
    for name, kind, status, changed, ends, more in (("admin", "PC", "SECURE", "2026-12-12T02:00:00Z", "2027-02-10T02:00:00Z", {}), ("admin", "AOS", "DEFAULT", "2026-10-27T02:00:00Z", "2026-12-26T02:00:00Z", {"clusterExtId": cl}),
                                                     ("nutanix", "AOS", "SECURE", "2026-11-01T02:00:00Z", None, {"clusterExtId": cl, "hostIp": {"ipv4": {"value": "10.68.40.31"}}}),
                                                     ("root", "AHV", "SECURE", "2026-11-01T02:00:00Z", None, {"clusterExtId": cl, "hostIp": {"ipv4": {"value": "10.68.40.21"}}})):
        pc.put("sups", {"extId": u(f"sup {name} {kind}"), "username": name, "systemType": kind, "status": status, "lastUpdateTime": changed, "expiryTime": ends, "hasHspInUse": False} | more)


def two_five_d(w, u) -> None:
    """2.5d: vs1 on every AHV cluster, and what nothing uses any more (Clean up), as checks/2.5d/serve_25d.py."""
    import copy

    from fakepc import P1, P2, volume_groups
    a, b = w.pcs[P1], w.pcs[P2]
    for cl in ("vortirgen", "blanchefleur"):
        b.put("vss", {"extId": u(f"vs1 {cl}"), "name": "vs1", "isDefault": False, "bondMode": "BALANCE_TCP", "mtu": 9000, "clusters": [{"extId": u(cl), "hosts": []}]})
    old = a.cat("AppType: Old")
    a.put("pols", copy.deepcopy(a.named("pols", "app-crm")) | {"extId": u("app-saved"), "name": "app-saved", "state": "SAVE"})
    a.put("pps", copy.deepcopy(a.named("pps", "pp-web")) | {"extId": u("pp-old"), "name": "pp-old", "categoryIds": [old]})
    volume_groups(w)  # some that nothing uses: Clean up offers their delete, and says why the others are left


def two_seven_c(admin, carol, monkeypatch, ids, pcs, vc) -> dict:
    """2.7c: live monitoring, as an admin and as an owner see it, on the lab of livelab.py. The key of HYCU is never recorded."""
    import fakehycu
    import livelab
    from fakepc import u
    from itfactory import livepages
    livelab.hycu(admin)
    livelab.fill(ids, pcs, vc, fakehycu.Hycu().install(monkeypatch))
    monkeypatch.setattr(livepages.menus, "sees", lambda c, key: True)
    pay = urllib.parse.quote(f"v:{ids['anna']}:{u('vm pay-db-01')}", safe="")
    vms = "/api/live/vms?view=all&q=&sort=&up=false&page=0"
    paths = ["/api/live", vms, "/api/live/backups", "/api/live/history?days=1&what=all&q=", *(f"/api/live/vm?ref={pay}&hours={h}" for h in (6, 24))]
    more = [f"/api/live/cluster?id={ids[n]}&hours={h}" for n in ("anna", "vsphere-dmz", "angharad", "vortirgen", "blanchefleur") for h in ((6, 24) if n == "anna" else (6,))]
    others = [f"/api/live/vm?ref={urllib.parse.quote(x['ref'], safe='')}&hours=6" for x in ok(admin.get(vms))["rows"] if x["n"] in ("crm-app-01", "crm-db-01", "dmz-proxy-01", "jenkins-01")]
    out = {"admin": record(admin, [*paths, "/api/live/clusters", "/api/admin/live", *more, *others]), "user": record(carol, paths)}
    assert all(x["status"] == 200 for r in out.values() for x in r.values()) and fakehycu.API_KEY not in json.dumps(out)
    return out


def test_make_demo_operations(admin, monkeypatch):
    """2.5a: IT operations and what people ask, as serve_25a.py shows them, put in the three recordings of test_make_demo (run after it)."""
    import conftest
    import fakepc
    import fakevc
    from conftest import _as
    from fakepc import u

    from itfactory import dr, itops

    monkeypatch.setattr(tasks, "me", lambda: "it-factory-1")
    monkeypatch.setitem(conftest.PEOPLE, "marie", ("pw-marie", "Marie Martin", ["Users", "Network"]))
    w = fakepc.Prisms().install(monkeypatch)
    monkeypatch.setattr(itops, "INLINE", True)
    monkeypatch.setattr(dr, "INLINE", True)
    two_five_d(w, u)
    two_seven_e(w, u)
    vcs = fakevc.lab_vcenter().install(monkeypatch)  # 2.5d: a vCenter with its standard vSwitches and its dvSwitch
    ids = fakepc.lab(admin)
    with db.session() as s:  # 2.5d: the address of each cluster: Clean up never offers the network they have it in
        from itfactory.tables import Element
        for k, n in enumerate(("anna", "angharad", "vortirgen", "blanchefleur")):
            s.get(Element, ids[n]).ips = [f"10.68.40.{40 + k}"]
        s.commit()
    ids |= fakevc.components(admin, ids["read"])
    vcw = ok(admin.post("/api/accounts", json={"name": "svc-itf-vcenter", "desc": "Writes the port groups in vCenter", "passwords": {"": "Demo-Vcenter-Passw0rd"}}))["id"]
    ok(admin.put("/api/rights", json={"map": RIGHTS}))
    adam, carol, marie = _as("adam"), _as("carol"), _as("marie")
    asks = {"policy": True, "container": True, "copies": True, "time": "2 working days"}
    ok(admin.put("/api/itops/settings", json={"acc": ids["write"], "accVc": vcw, "approve": {}, "ask": asks}))
    for src, dst, port, proto, n in (("10.68.41.20", "10.68.45.11", 443, "TCP", 254800), ("10.68.45.11", "10.68.45.21", 8080, "TCP", 250600), ("10.68.45.21", "10.68.45.31", 5432, "TCP", 617400),
                                     ("10.68.40.61", "10.68.45.11", 9100, "TCP", 80640), ("10.68.52.17", "10.68.45.31", 22, "TCP", 42), ("10.68.40.61", "10.68.43.31", 9100, "TCP", 312400),
                                     ("10.68.52.17", "10.68.43.31", 22, "TCP", 42), ("10.68.43.21", "10.68.40.90", 25, "TCP", 3360)):
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (date_trunc('hour', now()), :s, :d, :p, :o, 'ALLOW', '', :n)", s=src, d=dst, p=port, o=proto, n=n)
    change = lambda b, op, **body: ok(b.post("/api/itops/changes", json={"op": op, **body}))["change"]  # noqa: E731
    done = change(admin, "container", name="nkp-data", set={"rf": 2, "comp": True, "delay": 0, "ec": "OFF", "dedup": "OFF", "adv": 10 << 40}, clusters=[ids["anna"], ids["vortirgen"]])
    w.fail["DELETE /networking/config/subnets/" + u("net blanchefleur 713")] = "The subnet is being used by a task"
    change(admin, "delete", what="subnet", items=[{"pc": ids["pc-vortirgen"], "id": u("net blanchefleur 713")}], why="The tests of the old firewall ended in November.", typed="test-old")
    w.fail.clear()
    ok(admin.put("/api/itops/settings", json={"acc": ids["write"], "approve": {"Production": True}, "ask": asks}))
    out, items = _looks(admin, ids)
    for what, _cl, name, pc, i in items:
        r = admin.post("/api/itops/look", json={"op": "delete", "what": what, "items": [{"pc": pc, "id": i}]})
        if r.status_code == 200:
            out["delete"][f"{what} {i}"] = r.json()
        assert r.status_code in (200, 400, 409), (what, name, r.text[:200])
    waits = change(admin, "delete", what="subnet", items=[{"pc": ids["pc-anna"], "id": u("net anna 712")}, {"pc": ids["pc-vortirgen"], "id": u("net vortirgen 712")}],
                   why="The old DMZ firewalls were removed on 10 December. Nothing uses VLAN 712 any more.")
    crm = [f"v:{ids['anna']}:{u('vm ' + n)}" for n in ("crm-web-01", "crm-app-01", "crm-db-01")]
    change(adam, "protect", name="pp-crm", vms=crm, to=ids["vortirgen"], plan={"on": True, "name": "rp-crm"}, why="The sales teams work in it all day.")
    names = ok(admin.get("/api/itops/names"))
    picks = [{"pc": x["pc"], "id": x["id"], "new": r["keep"]} for r in names["subnets"] if r["vlan"] == "141" for xs in r["cells"].values() for x in xs if x["name"] != r["keep"]]
    # a demand of Carol, approved by her manager: the admin opens it in IT operations
    mine = [{"ref": f"v:{ids['anna']}:{u('vm ' + n)}", "tier": t} for n, t in (("pay-web-01", "Web"), ("pay-web-02", "Web"), ("pay-app-01", "App"), ("pay-db-01", "DB"))]
    seen = ok(carol.post("/api/ops-ask/policy/seen", json={"vms": mine}))
    did = ok(carol.post("/api/ops-ask/policy", json={"app": "Payroll", "vms": mine, "rules": [x["k"] for x in seen["rules"] if x["on"]], "needed": "",
                                                    "more": [{"who": "10.68.0.0/16", "port": "443", "proto": "TCP", "tier": "Web"}],
                                                    "why": "The salaries are paid from it on the 25th, and the auditors ask who can reach it."}))["id"]
    ok(marie.post(f"/api/demands/{did}/approve"))
    demand = next(x for x in admin.state()["dem"]["list"] if x["id"] == did)
    read = record(admin, ["/api/itops", "/api/itops/names", "/api/itops/lists", "/api/itops/switches", "/api/itops/unused", "/api/itops/vms?q=", f"/api/itops/asked/{did}"] +
                  [f"/api/itops/changes/{x['id']}" for x in ok(admin.get("/api/itops"))["changes"]])
    back = change(admin, "names", pick=picks)  # written after the recording of the lists: they still show names that differ
    read |= record(admin, [f"/api/itops/changes/{back}"])
    tested = ok(admin.post("/api/itops/settings/test", json={"acc": ids["write"]}))
    tried = ok(admin.post("/api/itops/settings/test", json={"acc": vcw, "vc": True}))
    forms = record(carol, ["/api/ops-ask/policy", "/api/ops-ask/container", "/api/ops-ask/copies"])
    idle = ok(admin.get("/api/itops/unused"))["rows"]
    owned = [r for r in idle if r["owner"]["key"]]
    who, owner = next(((n, b) for b, n in ((admin, "alice"), (adam, "adam"), (carol, "carol"), (marie, "marie")) if any(r["owner"]["name"].lower().startswith(n) for r in owned)), ("", None))
    mine = ok(owner.get("/api/cleanup/asks")) if owner else {"asks": []}
    asks = record(owner, ["/api/cleanup/asks"] + [f"/api/cleanup/asks/{a['id']}" for a in mine.get("asks", [])]) if owner else {}
    print("demo clean up:", len(owned), "owned of", len(idle), "; the owner who answers:", who, "; asks:", len(mine.get("asks", [])))
    lives = two_seven_c(admin, carol, monkeypatch, ids, w, vcs)
    ok(admin.post("/api/accounts", json={"name": "admin", "use": "Prism Central pc-anna", "passwords": {"": "Demo-Admin-Passw0rd"}}))
    nas27e = record(admin, ["/api/apps/files/shares", "/api/apps/objects/buckets", "/api/apps/objects/keys", "/api/admin/prism-passwords"])  # 2.7e: read with the lab above
    both = {"LOOK": {"status": 200, "body": out}, "CHANGE": {"status": 200, "body": {"": back, "container": done, "delete": waits, "enforce": waits, "out": waits, "protect": waits, "clean": waits}}, "TESTED": {"status": 200, "body": tested},
            "TRIED": {"status": 200, "body": tried}, "SEEN": {"status": 200, "body": seen}}
    for role in ("admin", "maint", "user"):
        path = OUT / f"{role}.json"
        rec = json.loads(path.read_text())
        st = rec["GET /api/state"]["body"]
        st["dem"]["opsAsk"] = admin.state()["dem"]["opsAsk"]
        rec |= forms | {"SEEN": both["SEEN"]} | (asks if role == ("admin" if who == "alice" else "user") else {})  # 2.5g: the page of demands of the owner shows what is asked
        anna = next(e["id"] for e in st["elements"] if e["name"] == "anna")  # 2.7c: the same cluster as in the recording of the first lab
        rec |= json.loads(json.dumps(lives["user" if role == "user" else "admin"], ensure_ascii=False).replace(ids["anna"], anna))
        if role == "user":
            st["menus"]["mine"]["live"] = "sees"
        if role != "user":
            rec |= nas27e
            acc = next(a["id"] for a in st["accounts"] if a["name"] == "svc-prism-net")  # the account that writes, in the vault of the sample lab
            st["opsN"] = 1
            st["dem"]["list"] = [demand | {"num": f"DEM-{max([int(x['num'][4:]) for x in st['dem']['list']] + [0]) + 1:04d}"}, *[x for x in st["dem"]["list"] if x["id"] != did]]
            vca = next(a["id"] for a in st["accounts"] if a["name"] == "svc-vcenter-net")  # 2.5d: the one of vCenter
            text = json.dumps(read | both, ensure_ascii=False).replace(vcw, vca).replace("svc-itf-vcenter", "svc-vcenter-net").replace(ids["write"], acc).replace("svc-itf-write", "svc-prism-net").replace('"num": "DEM-0001"', f'"num": "{st["dem"]["list"][0]["num"]}"')
            rec |= json.loads(text)
        text = json.dumps(rec, ensure_ascii=False, sort_keys=True, indent=0)
        for secret in (fakepc.WRITE_PW if hasattr(fakepc, "WRITE_PW") else "Write-Passw0rd", "Read-Passw0rd", "Demo-Vcenter-Passw0rd", "Demo-Admin-Passw0rd"):
            assert secret not in text, f"a password of the stand-in is in the {role} recording"
        path.write_text(text + "\n", encoding="utf-8")
