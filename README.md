# Adminbox

Service accounts, passwords, SSH keys, certificates, network addresses and a dependency map, with sign-in through Active Directory, LDAP or Authentik.

**To install, test, update or move it: [DEPLOYMENT.md](DEPLOYMENT.md).**

## Versions

| Version | What is new |
|---|---|
| 1.7a | How to access it: a web page has a **User** (Prism Element and Prism Central as `admin`, IPMI as `ADMIN`, vCenter as `administrator@vsphere.local` in the usual ways), shown next to its link; its **Path** is optional, and the grey example is no longer `/ui`. **Edit** on a cluster (in Components and on its page) opens **Edit the whole cluster**, with every setting of the cluster and its nodes; **Edit the cluster alone** keeps its description, who can see it and how to access its parts. The form of the cluster alone shows the network of its nodes, with a button to Network of the nodes, instead of network cards: saving a cluster no longer gives it cards made from its virtual IPs |
| 1.7 | **Edit the whole cluster**, on a cluster's page: the New cluster form filled with what exists, to rename, change addresses, environment, domain, redundancy and what it depends on, and add or remove nodes with their CVMs (type the cluster name to confirm a removal). Each part keeps its identity: what depends on it, its accounts, licences and bookings follow; addresses are released and taken in Network, rows in Environments follow, every change is listed before saving and written in Activity. **Network cards** for virtual machines and appliances (Prism Central, vCenter, NDB, CVMs): each card in a subnet with its address, instead of vswitches and switch ports. **Text size and font** for each person (Onest, Atkinson Hyperlegible, the computer's font or JetBrains Mono; 90 to 150 %), with a default for everyone. **Column widths**: drag the edge of a column title on any table, kept for each person; double-click for the usual widths. **Export**: sort each table by any column and filter it; only the matching rows are downloaded and copied. Environments: remove an account from a server. The sign-in page preview is a true miniature. No database change |
| 1.6 | Network, Subnets: **Scan all the subnets now**, and **automatic scans** every few hours (1 to 168, from an hour you choose, all subnets up to /22 or the ones you tick), with what answers for the first time or stops answering written in Activity and sent to syslog. Make a cluster from a scan can **replace the components already on these addresses** (type the cluster name to confirm): their links, parts and ranges move to the new ones. A cluster's page has **Network of the nodes**: one layout for every node (vswitches, bond mode, switch of each NIC), then only the ports per node, and one layout for every CVM (subnet and vswitch of each NIC); a switch port is never used twice. In a cluster's form, **How to access its parts**: set once per kind (every node: SSH, IPMI over HTTPS; every CVM: Prism, SSH, SCP). **Ways in** is now **How to access it**, and SCP is a new kind. Adding a member to an AHV cluster lists only the components in its subnets (vSphere: other subnets marked Metro). Administration, Categories and Component types: a **+** after four names opens the whole list as a table to sort and filter. These pages are for a computer screen |
| 1.5b | Components: in It depends on and It is used by, the parts of clusters (nodes, CVMs, workers) are hidden by default, so a Prism Central lists only the clusters; Show the parts of clusters too, a search, or a ticked part shows them |
| 1.5a | New cluster: an address taken in a subnet under another name (often by a scan that read the DNS) can be taken over for the new component, one by one or all at once, with Undo; Activity keeps the old name. Never an address on a component, a gateway, or one in a DHCP or reserved range |
| 1.5 | Cluster booking, for everyone: ask for one or two Nutanix AHV clusters for some days, with what will be deployed (NKP, NDB, Objects, Files, Flow Virtual Networking...), the whole cluster or part of it, the network, replication between the two clusters, clean or keep at the end, and why. No other booking on those dates: booked at once. Dates that cross another booking: it waits for another admin, who approves (the clusters are shared) or refuses with a reason. Calendar of 8 weeks; cancel before the start, give back early. Admins choose the clusters that can be booked, the longest booking and the deployment choices. Justifications and names encrypted. Migration 0011 only adds a table |
| 1.4 | Administration, Licences, for admins only: serial numbers and licence files with their end date and renewal contact. Each product says what its licences attach to: every server of a category (Windows Server 2022 and 2025, Standard and Datacenter, such as `w2k22ServerStd`), a vCenter, clusters of a vCenter (ESXi), a Prism Central (Nutanix licence file), components of a type, or nothing. **What needs you** lists licences ended or ending within 90 days, more servers than bought, and what has no licence. Serials, files, contacts and notes are encrypted; the serial is never in the page data, each Show, Copy and download is in Activity. New component type vCenter. Fixed: `change-key` now also encrypts the phone codes again. Only new tables: a 1.3 database opens in 1.4 unchanged. |
| 1.3 | Administration, VPCs and overlay: VPCs of Nutanix Flow Virtual Networking and Tier-1 gateways of VMware NSX, each an address space of its own (the same range may live in two VPCs behind NAT), with their external networks, BGP gateways and peers, floating IPs, and the underlay (TEP pool, MTU, top-of-rack pair, AS number, prefixes kept out of BGP). Adminbox refuses a routed range announced twice or on top of the physical network; Checks lists what often breaks an overlay; Path to the switches shows the way out; Import reads the JSON answers of Prism Central (networking API v4) and NSX (Policy API). General settings, Sign-in page: a picture, a logo, a welcome text, and a notice people must accept before they sign in, each acceptance in Activity. Pictures are read from their bytes, without SVG, cleaned of photo details, kept in the database and served by Adminbox itself. Only new tables: a 1.2 database opens in 1.3 unchanged. |
| 1.2 | Phone codes (MFA, TOTP), optional: in General settings, Sign-in, nobody, each person, admins or everyone; any authenticator app (Microsoft Authenticator, Okta Verify, Google Authenticator, KeePassXC…), no Internet needed, 10 recovery codes, never for the emergency account. Sign out after 15 minutes without activity and a 30-minute pause after five wrong passwords or codes, both set in Sign-in. Administration, Logs and monitoring: sign-ins of the last 24 hours or 7 days, the last sign-in of each person (when, from where, how), who is signed in now, paused names; the activity sent to a syslog server or SIEM (RFC 5424 over TLS, TCP or UDP, with a test message and a queue when it cannot be reached); `/metrics` for Prometheus with a token, a Grafana dashboard, and Prometheus and Grafana next to Adminbox (`scripts/setup-monitoring.sh`) or in Kubernetes (ServiceMonitor). Ways into each component (web page, SSH, RDP, VNC, Telnet, any link), added from what a scan found. New cluster from a subnet scan, which takes over addresses scanned for the same name. The Helm chart uses the image of its own version. CI lists known flaws and makes an SBOM. |
| 1.1 | New cluster, in Administration, Components: a cluster, its nodes and their controllers in one form, for Nutanix AHV (with its CVMs), VMware vSphere, Microsoft Hyper-V, Oracle RAC, Kubernetes (control plane and workers, load balancer pool, pod and service networks) and others. Each address says what it is for, and is taken in its subnet. The form checks addresses, ranges, switch ports and names as you type, and the server checks them again. A CSV template per platform fills the whole form. Environments shows one row per cluster, with its nodes and controllers listed when you select it |
| 1.0f | Updates from the browser: Administration, Updates checks a file you signed on your PC (scripts/sign-update.sh), and a small updater service on the server installs it after a backup, or goes back. Component types and server categories sit under main types and main categories, with a two-level menu; admins add, rename and join them, and choose an icon for each type. A name corrected on an address in Network is also corrected on its server in Environments, and the other way round. New directory groups show up without reloading the page |
| 1.0e | Brings the data of Strongbox 1.0c into Adminbox (`scripts/from-strongbox.sh`): 1.0d started empty. Subnet scans find DNS names again on small servers: name lookups no longer wait behind the pings and run out of time. "Add to Environments" in a scan opens a form. The version is shown on the sign-in page and under your name in the menu |
| 1.0d | Strongbox is now called Adminbox: application, commands, folders, database and images (see DEPLOYMENT.md to switch). The database is alone with Adminbox on an internal Docker network and cannot connect out; on Kubernetes, a NetworkPolicy blocks its outgoing traffic. Subnet scans show the name Adminbox knows when the DNS has none, and say when the DNS disagrees. The guide explains Git: SSH keys, new projects, keeping copies in step, deleting |
| 1.0c | Dependency map for large labs: focus on one component, filter by type, addresses that open in a new tab or as a bookmark. Clusters with their CVMs and nodes, folded into one box; a cluster needs N of its CVMs. Each node's network: vswitches, bonds, NICs and the switch port of each NIC. Several failures at once with Shift+click |
| 1.0b | First release, on PostgreSQL 18. Vault of service accounts, passwords and SSH keys; certificates; network addresses with subnet scan and import from a CSV file; dependency map; API forms; teams and approvals; projects with objective, links and files, dates written MM/DD/YYYY, and critical projects whose due date only managers change. User names, the text that names people, and documents are encrypted in the database |

## What is where

| Folder | Content |
|---|---|
| `adminbox/` | The application: Python, FastAPI, PostgreSQL |
| `adminbox/routes/` | One file for each part: sign-in, phone codes, vault, certificates, network, components, clusters (New cluster), VPCs and overlay, licences, cluster booking, the sign-in page, API forms, settings, Logs and monitoring, updates |
| `adminbox/monitoring/` | The Grafana dashboard, also given by Logs and monitoring and by the Helm chart |
| `monitoring/` | Grafana settings for `scripts/setup-monitoring.sh`: Prometheus as data source, the dashboard in the folder Adminbox |
| `adminbox/migrations/versions/` | The changes of the database tables, applied in order when Adminbox starts |
| `adminbox/static/` | The finished interface, made from `frontend/`. It is kept here so that installing needs no Node |
| `frontend/` | The source of the interface: `pages/` for what people see, `src/app.js` for what it does |
| `tests/` | Automated tests |
| `samples/` | The sample application, to open in a browser, and an example of the export |
| `adminbox.code-workspace` | Opens the project in Visual Studio Code, with ready-made commands in Terminal, Run Task |
| `scripts/` | Commands for the server: setup, check, backup, restore, the updater (`updater.py`, `install-updater.sh`); and for your PC: `sign-update.sh` |
| `helm/adminbox/` | Kubernetes |

## Security, in short

- Every password and private key is encrypted with AES-256-GCM before it reaches the database. The master key is never in the database.
- Each encrypted value is tied to its own record: one copied onto another record cannot be opened.
- User names (people and service accounts) are encrypted too, with AES-SIV: the same name always gives the same encrypted text, so Adminbox can still find "the addresses of this person" without the name in the database.
- Display names, Activity and project history, project links and files, API calls, certificates and certificate requests are encrypted with AES-256-GCM.
- Activity is searched through keyed fingerprints of each word, kept in an index; part of a word is found by reading and decrypting the newest 200,000 records.
- Host names, IP addresses, subnets and component names stay readable: they are network data, not people.
- Rights are checked by the server at every request. A restricted account does not exist for a user, even when searching.
- Every sign-in, every password shown or copied, and every change is recorded in Administration, Activity, and can be sent as it happens to a syslog server or SIEM, over TLS.
- A phone code (TOTP) can be asked after the password: its secret and the recovery codes are encrypted or kept only as keyed hashes; a code works once. Wrong codes count as wrong passwords.
- `/metrics` answers only with a token, kept as a keyed hash. Names nobody uses are counted together, so a guessed name never appears in Prometheus.
- API calls always use the person's own directory account. Its password is never stored.
- The container runs as an ordinary user, with no privilege and a read-only file system. It cannot change its own code: updates from the browser are installed by a separate service on the server, and only when signed by a key that never leaves your PC.
- The database publishes no port, and is alone with Adminbox on an internal network: it cannot connect to anything, not even the server.
- The pictures of the sign-in page are read from their bytes (PNG, JPEG or WebP only, never SVG), cleaned of photo details, and served by Adminbox with their own strict rules: the sign-in page loads nothing from outside.

## Change something

**The application.** Run the tests, in containers:

```bash
sudo docker compose -f docker-compose.test.yml run --rm test
```

**The interface.** With Node 22, then push `adminbox/static` with the rest:

```bash
cd frontend
npm ci
npm run build
```

**Add a new part.** Create a file in `adminbox/routes/` with a `router`: it is loaded automatically. If it needs tables, add them in `adminbox/tables.py` and write the next file in `adminbox/migrations/versions/`. Every new address must be added on purpose to one of the lists in `tests/test_rights.py`, or the tests fail: this is how nothing is exposed by mistake.
