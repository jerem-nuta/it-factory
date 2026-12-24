# IT Factory architecture, in TOGAF views

Version 2.6b, 20 December 2026. This document describes IT Factory as it is, then where it goes. It follows the phases of the TOGAF Architecture Development Method: vision and principles, then the business, data, application and technology architectures, then the opportunities, the migration plan and the governance. The diagrams are in Mermaid, so GitLab and GitHub draw them; they follow the layers of ArchiMate (business, application, technology).

The **design register** holds the details that change often: requirements (R-xx), risks (K-xx) and architecture decisions (D-xx), each with its TOGAF domain. This document names them where they apply. Register: the Sheet "IT Factory design register" in Claude, kept up to date with each version.

## 1. Vision and principles (phase A)

**What IT Factory is for.** One place, in the lab and owned by the team, for what an infrastructure team needs every day and must never lose: the passwords and keys of service accounts, the inventory of what runs (clusters, nodes, switches, networks, versions), who depends on what, and the work around it (approvals, projects, cluster bookings, licences, IT demands).

**Who it is for (stakeholders).**

| Stakeholder | Concern |
|---|---|
| Infrastructure engineers (users) | Find a password or a way in fast; ask for what they need; know what runs where |
| Admins | Keep the inventory true; decide who sees what; answer requests; keep IT Factory itself running |
| Managers | Approve what needs approving, never their own requests; see critical projects |
| Security and audit | Every secret encrypted, every access recorded, nothing leaving the lab unless chosen |
| The owner of the lab (Jerem) | Updates he signs himself; a design he can explain; no outside service by default |

**Principles.** Each has its rationale and what it implies.

| Principle | Rationale | Implications |
|---|---|---|
| P1. Nothing leaves the lab by default | The vault opens the lab: it must not depend on, or talk to, the Internet | No call home, no outside fonts or scripts; syslog may go outside over TLS when an admin chooses (D: syslog); AI add-ons talk to a model in the lab unless an admin allows another |
| P2. Secrets are encrypted with a key outside the database | A stolen database or backup must give nothing secret | AES-256-GCM tied to each row, AES-SIV for names that must stay unique; the master key in `/etc/it-factory/master.key`, never in a backup |
| P3. Every action is recorded | Audit, and trust between admins | Activity for every change, reveal, approval and reading; Activity itself encrypted |
| P4. Separation of duties | A person never approves their own request | Bookings, access to passwords, project dates and IT demands: another person answers |
| P5. Least privilege | People see only what they need | Rights Admin, User, Manager from directory groups; restricted accounts and components; teams |
| P6. Only signed code runs | Nobody can put code on the server through IT Factory | Updates are Git bundles signed with a key that never leaves the PC; checked before anything changes |
| P7. Data between versions is only added | Any backup restores into a newer version | Migrations add tables and columns, never rename or drop; a test per version upgrades a full database of the previous one |
| P8. Plain words | People act on what they read | Pages, messages, comments and this document say what happens, in plain English |
| P9. Read before write with outside systems | IT Factory must not break what it describes | Prism, scans and imports only read; actions on other systems come only from forms a person sends: API forms, and the automation of IT demands once a demand is approved (1.9b) |

## 2. Business architecture (phase B)

**Roles.** User (signs in through the directory), Admin, Manager (a right on top of Admin or User), team member (a directory group in a team), the emergency account (local, when the directory is down; no phone code).

**Capabilities.**

```mermaid
flowchart LR
  subgraph Keep secrets
    V[Vault: accounts, passwords per environment, SSH keys] --> AP[Approval to see a password]
    MS[My secrets] --- C[Certificates and requests]
  end
  subgraph Know the lab
    CO[Components and clusters] --> DM[Dependency map]
    N[Network: subnets, IPAM, scans] --> CO
    VPC[VPCs and overlay] --> N
    VE[Versions, also read from Prism] --> CO
    EN[Environments: servers of the vault]
  end
  subgraph Organise the work
    PR[Projects and approvals] --- BK[Cluster booking]
    ITD[IT demands] --- LI[Licences]
    AF[API forms]
  end
  CO --- EN
  V --- EN
```

**IT demands, the process (1.9).**

```mermaid
sequenceDiagram
  actor P as Person
  actor M as Manager (not P)
  actor T as Team
  participant A as IT Factory
  P->>A: fill a published form, send
  A-->>P: DEM-0012, waiting for a manager
  M->>A: approve, or refuse with a reason
  A-->>T: in To answer
  T->>A: take it, write to the person
  T->>A: mark done with what was done, or refuse with a reason
  A-->>P: done, the answer of the team
  Note over A: every step and message in Activity; answers encrypted
```

## 3. Data architecture (phase C, data)

**Main entities.** People and sessions; directories and group rights; accounts and their passwords per environment; servers (Environments); components (`element`) with their parts, dependencies, network, access and versions; subnets and addresses; VPCs; licences; projects and requests; bookings; IT demand forms and demands; settings; Activity.

**Classification and protection.**

| Class | Examples | Protection |
|---|---|---|
| Secret | Account passwords, SSH private keys, personal secrets, directory bind password, phone code secrets | AES-256-GCM with the master key, each value tied to its row; shown only on demand, recorded in Activity |
| Personal or sensitive | People's logins and names, Activity, project texts, booking justifications, licence serials, IT demand answers and messages | Logins with AES-SIV (deterministic, so unique and searchable by keyed fingerprint); the rest AES-256-GCM |
| Never stored | People's directory passwords, session cookies, the emergency password | Checked by the directory; only hashes kept (Argon2 for the emergency password) |
| Clear, on purpose | Component names, FQDNs, addresses, subnets, VLANs, versions, statuses, dates | Needed to sort, search, scan and find conflicts; not secret |

**IT demands (1.9).**

```mermaid
erDiagram
  DEMAND_FORM ||--o{ DEMAND : "copied into each demand"
  DEMAND_FORM {
    string id
    string name "unique"
    json fields "the draft"
    json live "the published copy people fill"
    json who "everyone, teams, admins"
    bool approve "a manager first"
    string team "answers; empty: admins"
    bytes offers "new choices typed, encrypted"
  }
  DEMAND {
    string id
    int num "DEM-0012"
    string st "wait, todo, doing, done, refused, cancelled"
    bytes answers "encrypted, with labels"
    bytes log "events and messages, encrypted"
    text who "login, AES-SIV"
  }
```

Versions read from Prism are kept with each component (`meta.vers`, where each came from in `meta.vsrc`, updates offered in `meta.upd`, firmware in `meta.fw`); how to read a Prism is in `meta.prism` with the id of a vault account, never a password.

**What runs on the clusters (2.1).** A cluster keeps its capacity and usage in `meta.cap` (cores, threads, GHz, memory, storage, what is used, its VMs and what they were given) and its storage in `meta.sto` (containers, volume groups), with the Prism Central that manages it in `meta.pc` and its vCenter in `meta.vc`; a Prism Central keeps its region in `meta.region`. The VMs of a cluster are in the setting `vms:<component id>` and the subnets of a Prism Central in `pcnets:<component id>`, out of the components so that every page does not carry them; both go with the component. A subnet keeps the name each cluster gives it in `subnet.aliases` (migration 0014); a VLAN that Prism has without addresses is kept in the setting `vlans`. VM names, owners and projects are clear, like component names: they are what Prism shows to its own viewers.

**The two views (2.5e).** A component is in the view of its type: the usual ones are in `views.py`, those an admin moved in the setting `names.type` (`views`). A component made from a reading has `meta.src` (`{"ndb", "id"}`, `{"app"}` or `{"k8s"}`, and the name, environment, team and clusters that were written). An NDB keeps its form when an admin said it in `meta.ndb.form` (`{"form", "vms": {part: [VM]}}`); an NSX Manager is in `meta.nsx`, and what was read of it in the setting `nsx:<component id>`. `GET /api/components/views` gives, for each component, its line, its state and what is under it; `GET /api/map/apps` the databases and applications of the map.

**Traffic between VMs (2.2).** The hit logs of Flow Network Security become totals, never stored as lines: `flow_hour` (by hour and pair of addresses, port, protocol, action and policy; 14 days by default) and `flow_day` (by day; 90 days). Clear on purpose: addresses, ports and policy names, as elsewhere. Only the receiver writes them. They are neither backed up nor moved (not in `CONTENT`): the next hit logs count again. The setting `flows` holds the Prism Central addresses to read and the days kept; `flows_status` what the receiver saw in the last minute, with at most five lines it could not read, cut to 300 characters, replaced each minute.

**Free and stretched subnets (2.2).** A subnet keeps `free` and `free_at`, `stretch` (`{"on", "how": fvn or fabric, "sites": [{"region", "cls"}]}`) and `given` (`{"demand", "num", "to", "at", "by"}`); an Ask for a subnet demand keeps `ask` (`{"env", "st", "sites", "n", "ip", "given", "prism"}`; `prism` is one row per cluster: `{"cl", "name", "pc", "region", "state": waiting, running, created, exists or failed, "detail", "at", "ext"}`). The form itself is built in (`routes/freesubnets.py`), offered by the setting `subnetask` (`{"on", "approve", "team", "time", "prismAcc", "dns", "domain"}`). Create in Prism is `prismnet.py`: it reads the cluster by name, looks for a subnet with the same VLAN there, sends the v4 subnet and follows its task, with no database session open during the calls; four clusters at once at most, in threads. Migration 0017 adds the columns.

**Lifecycle.** Nightly backups (`scripts/backup.sh`) keep everything encrypted; restoring needs the master key. Activity is kept; sessions are not backed up.

## 4. Application architecture (phase C, applications)

```mermaid
flowchart TB
  B[Browser: pages compiled from frontend/pages, app.js] -->|HTTPS, JSON| W[Web application: FastAPI, itfactory/routes]
  W --> ST[state.py: what one person may see]
  W --> CR[crypto.py: master key, AES-GCM, AES-SIV]
  W --> DB[(PostgreSQL 18)]
  S[Scheduler thread: automatic scans each slot] --> SC[scanner.py]
  S --> PZ[prism.py: versions from Prism]
  W --> DIR[directory.py: AD, LDAP, FreeIPA] 
  W --> SSO[sso.py: SAML, OpenID Connect, Authentik]
  W --> API[apiforms.py: API forms, person's own account]
  PZ -->|GET, and the v3 VM list; Viewer account| PRISM[Prism Central v4 / Prism Element v2.0]
  W --> INV[routes/inventory.py: VMs of a cluster, subnets from Prism]
  W --> VP[routes/vmpage.py: Open a VM, the page of a VM, VM traffic]
  W --> VW[views.py: the Management view, the Application view, their pages]
  S --> AP[apps.py: databases of NDB, applications, Kubernetes clusters added by the readings]
  S --> NS[nsx.py: an NSX Manager, GET only] -->|HTTPS, Policy API, role Auditor| NSXM[NSX Manager 4.x]
  B --> V22[views22.js: Where it runs, What it needs, VM traffic; the pages of a cluster and a VM]
  W --> AO[routes/addons.py: Add-ons] -->|request file| U
  B --> LV[levels.js: the map by levels, laid out in the page]
  W --> AU[automation.py: IT demand steps, in a thread]
  AU -->|vault account without approval, HTTPS, published CAs| EXT2[Prism Central, other APIs, webhooks]
  W --> SY[syslog.py: RFC 5424 over TLS]
  W --> M[/metrics for Prometheus/]
  U[Updater service on the host] -->|signed bundle, git, docker compose| W
  PC2[Prism Central] -->|syslog: Security Policy Hitlogs, TCP or UDP 5514| FL[it-factory-flows: flows.py, the same image]
  FL -->|totals each minute| DB
  W --> ZC[ztf.py] -->|job, token, network addons| ZT[it-factory-ztf: ZTF 2.1.1 and jobs.py]
  DW[Demo window: demo.js = demo-shim.js + app.js] -->|GET /api/demo, once| W
  DW -.->|every other call answered in the browser| DW
  ZT -->|Foundation Central, Prism Central, IPMI| NX[Nutanix nodes and clusters]
  W --> DC[deploycl.py: deploy a booked cluster, end its booking, in a thread] -->|Foundation VM, Foundation Central, Redfish, Prism Element, SSH to a CVM| NX
  DC --> ZC
```

**Interfaces.** One REST API under `/api`, used only by the pages (a header proves the call comes from them); every route says who may call it in its docstring and is listed in `tests/test_rights.py`. Sign-in through the directory, or SAML and OpenID Connect. Outgoing: the directory, Prism (read), API forms (a person's own call), syslog, Prometheus reads `/metrics`. Every outgoing HTTPS call trusts the certificate authorities published in Certificates, and the public ones that come with the image: the CAs of the lab must be published; an admin reads what a server sends (`POST /api/certificates/inspect`, reading trusts nothing) and publishes one of its CAs after comparing its SHA-256 fingerprint (`POST /api/certificates/trust`, a server's own certificate is refused).

**Rules held by the server, not by the pages:** rights per route; who sees what (`state.py`); separation of duties; every answer of an IT demand checked against the published form; addresses refused when only the server itself could reach them.

## 5. Technology architecture (phase D)

| Layer | Choice |
|---|---|
| Host | Rocky Linux 10 VM on Nutanix AHV; SELinux enforcing; firewalld |
| Runtime | Docker Compose, project `it-factory`: `app` (Python 3.13), `db` (PostgreSQL 18) on an internal network the host itself cannot reach, with one way out when Restore to any minute is on, to its bucket (2.5f, `bucket`); optional Prometheus and Grafana (profile `monitoring`); from 2.2, `flows` (the receiver of Flow logs, the same image, profile `flows`) and `ztf` (ZTF 2.1.1 with a job server, profile `ztf`), each off by default |
| Networks | `default` (browsers, directories, Prism, scans); `database` (internal: the database, IT Factory, and from 2.2 the flow receiver); `monitoring` (internal); `addons` (internal, 2.2: IT Factory and ZTF) |
| Sizing (2.2) | Jerem's server: 4 vCPU, 16 GB, 30 GB for `/`, and `sdb` (XFS, 100 GB or more) on `/data`, where Docker keeps everything (`data-root: /data/docker`; Docker waits for `/data`); 8 vCPU and 200 GB for 5 Prism Centrals and 10,000 VMs; CPU type of the host (x86-64-v3, AES-NI); `scripts/tune-rocky.sh` for the rest |
| Alternative | Kubernetes with the Helm chart (NetworkPolicy for the database, ServiceMonitor) |
| TLS | Your certificate, or a self-signed one IT Factory makes for its address |
| Code | GitLab `jerem/it-factory` and GitHub `jerem-nuta/it-factory`; CI: lint (ruff, ESLint, Prettier), tests on PostgreSQL 18, image, Trivy and SBOM |
| Updates | Signed `release-X` tags in Git bundles; the updater checks, backs up, builds, starts, checks, and goes back by itself on failure |

## 6. Opportunities, solutions and migration (phases E and F)

| When | What | Register |
|---|---|---|
| After 1.9 | **AI add-ons**, designed below; built in the next version | ROADMAP |
| Each version | Docstrings for the remaining core modules (listed in `ruff.toml`); the UML document and the guides | ROADMAP |

### AI add-ons (designed in 1.9, built later)

```mermaid
flowchart LR
  P[Person] --> AD[Add-on: IT demands helper, form designer helper, automation mapping, Ask the lab]
  AD -->|only the data its scope allows; never secrets| GW[AI gateway in IT Factory: redaction, limits, Activity]
  GW -->|OpenAI-compatible API| LLM[Model in the lab: Ollama, vLLM, Nutanix Enterprise AI]
  GW -.->|only if an admin allows it| EXT[Outside provider]
  AD -->|a proposal| P
  P -->|checks and confirms| A[IT Factory acts]
```

- **Off by default.** Administration, AI: the model's address, the model, an API key kept in the vault, the add-ons turned on, a daily limit per person.
- **Each add-on declares its scope**: the IT Factory data it may read (such as published forms, components, subnets). The gateway builds the context from that scope only; passwords, keys, serials and encrypted texts are never sent; a filter removes anything that looks like a secret.
- **The AI proposes, a person confirms.** No add-on changes anything by itself.
- **Recorded:** every call in Activity (who, add-on, size), never the full prompt.
- **First add-ons:** IT demands helper (describe the need in words: the form is chosen and filled, the person checks and sends); form designer helper (describe a form: fields, lists and rules are drafted); automation mapping (read a Swagger file, map the form's fields to the inputs); Ask the lab (questions on components, networks, versions and dependencies, answered from what the person may see).

### Replication and copies (built in 2.0)

```mermaid
flowchart LR
  subgraph A[Server A, in use]
    APP_A[IT Factory] --> DB_A[(PostgreSQL)]
  end
  subgraph B[Server B, standby: IT Factory stopped]
    DB_B[(PostgreSQL, read-only)]
    CP[copies, last 7]
  end
  DB_A -->|2. streaming over TLS, verify-full, slot| DB_B
  A -->|1. backup over SSH, forced command| CP
  CP -->|restored when B is not a replica| DB_B
  APP_A -->|S3 export: locked file, scheduled| OBJ[(Nutanix Objects)]
  LB[HAProxy + Keepalived VIP] -.->|4. two app servers| APP_A
  LB -.-> APP_C[IT Factory on server C]
  APP_C -.-> PAT[(PostgreSQL with Patroni)]
```

1. **Standby from backups** (`scripts/standby.sh`): A sends each backup over SSH with a key whose only right is `standby.sh receive` on B; B checks it, restores it into a new database, and swaps it in only when it worked. RPO: the interval (an hour by default).
2. **Streaming replica** (`scripts/replica.sh`): PostgreSQL physical replication over TLS, B checking A's certificate (`verify-full`), the `replicator` role allowed from B's address only, a slot capped at 10 GB. RPO about a second. B's app is held by a Compose profile (`promoted`) until the failover.
3. **Both:** the replica, plus the copies kept as files on B.
4. **Two app servers on HA PostgreSQL:** sessions, pauses and locks are already in the database; each copy writes a heartbeat (setting `copies`); the scheduler takes each slot under a row lock; updates are rolled one server after the other (migrations only add).
5. **Encrypted export to S3:** the `.it-factory` backup file (password-locked, secrets still under the master key), sent by a scheduler slot on one copy only; Signature Version 4 written in IT Factory, checked against AWS's own library.

Failover: `standby.sh failover` on B (promotes when streaming, starts the app, runs `check.sh`); the DNS name or the VIP moves to B. In every option: the same master key and version on both servers, and a failover tested once.

## 7. Governance (phase G and H)

- **Before a version:** the demo or screenshots when asked; the design register updated (requirements, risks, decisions).
- **Gates in CI:** lint, all tests (a full database of the previous version upgraded each time), the image scanned (a critical flaw stops the pipeline).
- **Release:** a commit and tag `vX`, a full package and a bundle from the previous version, checked to give the same files; signed by the owner on his PC.
- **Change requests** come from the owner; each decision that matters is a D-xx row of the register.

## 8. Decisions of 1.9

| Decision | Why |
|---|---|
| IT demands keep a published copy of each form (`live`) | Admins change a draft without changing what people fill |
| A form that asks for approval cannot be published without a Manager group | No demand can wait forever |
| Answers are checked again by the server against the published form | The pages only help; the rules hold even for a call made by hand |
| New choices typed by people are offered, not added | Admins keep the lists clean |
| Prism is read with a vault account that needs no approval, GET only | The server reads by itself, at night too; it must never change Prism |
| A version typed by hand forgets that it came from Prism | The page never claims a source that is no longer true |
| The address of IT Factory lives in the database | Changed from the page; `ITFACTORY_HOST` is only the first name |
| ruff, ESLint and Prettier gate CI; Prettier formats `app.js` | Readable code, the same style everywhere, mistakes found before tests |

## 9. Decisions of 1.9a and 1.9b

| Decision | Why |
|---|---|
| Admins read a server's certificates and publish one of its CAs after comparing the fingerprint; a server's own certificate is refused | Trust stays explicit and checked against the PKI, never "accept this certificate" |
| The automation of a demand is copied into the demand when it is sent (`demand.auto`) | The manager approves what will run; a later change of the form does not change it |
| The address of each step is fixed by the admin; answers only fill the path (URL-encoded), headers and JSON body | A person cannot send IT Factory to another host through a demand (no SSRF through answers) |
| Steps sign in with a vault account that opens without approval, never a password typed in the form; secrets in Swagger inputs come only from the vault | Secrets stay in the vault; IT Factory can run by itself, and Activity names the account |
| Each form chooses: the team presses Run, or it runs by itself after approval; optionally marks the demand done | Some actions need a person's eye, others are routine |
| Calls run in a thread; a run is marked started in the request, so two never overlap; a run older than 15 minutes without an end is shown as stopped | Long calls (an AWX job) never hold a page or a database lock |
| What was sent and answered is kept with the demand, encrypted, for the team and admins; the person who asked sees results only | Troubleshooting without exposing internal answers to everyone |

## 10. Decisions of 2.0

| Decision | Why |
|---|---|
| Replication is done by PostgreSQL and by two scripts on the servers, not by the app | The app container cannot change the host (read-only, no root); PostgreSQL's own replication is proven and fast |
| On server A, the database is published on one address, for server B only (`pg_hba.conf`), over TLS with `verify-full` on B | The database network stays internal for IT Factory; replication cannot be used by anyone else, nor faked |
| The copy over SSH uses a key restricted to one command (`restrict,command=`) and a sudo rule for that command only | Server A can hand over a copy, and nothing else, even if its key is stolen |
| B restores into a new database and swaps it in only when the restore worked | A damaged copy never replaces a good one |
| IT Factory on B is held by a Compose profile until the failover | An update or a `docker compose up` on B never starts it against a read-only database |
| The S3 export is the existing backup file, locked with an export password kept in the vault's settings (encrypted) | Two keys are needed to read it: the export password and the master key; neither is in the bucket |
| S3 signing (Signature Version 4) is written in IT Factory, with no new dependency, and tested against vectors made by botocore | One less package to watch; the same signature as AWS |
| Each copy of the app writes a heartbeat; the Updates and Replication pages warn while versions differ | Two app servers are updated one after the other, and nobody forgets the second |

## 11. Decisions of 2.0b

| Decision | Why |
|---|---|
| A dry run sends GET in place of a change, per step, chosen by the admin (check, not sent, sent) | Most REST APIs answer a GET on the same address: it proves the address, the sign-in and the certificate without changing anything. A step that only reads can be sent for real. |
| AWX runs in check mode only when its template allows the job type on launch (the AWX step was removed in 2.2) | AWX ignores `job_type` otherwise and would run for real: IT Factory asks the template first and says what to tick. |
| A typed user name and password live for one run only | Prism Central has two sign-in pages (a Company ID, a Nutanix local account): the API takes both with Basic auth. The password is never saved, never in Activity, masked in the results. |
| The Components tree is folders of types, defined by admins, separate from the main types of the menus | Vendors and products (Nutanix, then Prism Central) do not match the main types (Clusters, Management). One type, one folder; parts of a cluster always under their cluster. |
| Clusters from Prism go through New cluster and Edit the whole cluster, run in a savepoint to show them and undone | One set of checks for every path; what the admin sees is what will happen, problems included. |
| Nothing from Prism removes anything; the automatic scan only adds what is new | A node missing from Prism may be in maintenance or a read may be partial: removal stays a human decision. |
| A card from Prism is kept only with its switch; a switch found by LLDP is added | The network of the nodes needs a switch for each card (failures follow switches). LLDP gives the switch's name and management address. |
| The full map draws a transitive reduction of the links | The cluster depends on its switches and its nodes, but through its CVMs and nodes already: drawing every link hid the structure. The links still count for what stops. |
| Looking inside is a path of steps (component, kind shown under it), computed in the page from the links already there (2.0c) | No new data or route: the parts of a component and what it needs directly, by type, give every step (cluster, CVMs, node, switches) |
| Switches, networks and firewalls are kept on the bottom row of the map (2.0c) | They are what everything else stands on; an unused switch at the top read as if it depended on the clusters |
| A switch fabric is a component of type Switch fabric, with its switches as parts and a group "one of them" (2.0d) | The same model as a cluster and its nodes: the Tree, the folding and Looking inside work without new data. The nodes keep each card on its own switch, so one switch down stays Limited and the whole fabric down stops them. |
| On the map, the switches fold into the fabric's own box, not into a separate "nodes" box (2.0d) | A fabric is only its switches: one box says it all, and it unfolds like a cluster |
| A category in use can be deleted, taken off its servers and accounts (`?everywhere=true`); a component type in use cannot (2.0d) | A category only sorts things: removing it loses nothing else. A component always needs a type: join it into another instead |
| A Nutanix cluster's type follows its hypervisor: AHV cluster, Nutanix ESXi cluster, Nutanix Hyper-V cluster, with the host role and New cluster platform to match; Prism says which from each host (2.0e) | An ESXi cluster called AHV, its hosts AHV host, misleads people and the AHV-only screens (OVS bridges, bond modes). Prism's virtual switches are AHV only: on ESXi the network stays what the admin entered |
| Fabrics are made in Administration, Components, from a dedicated editor, with suggestions from the switch names (2.0d) | The generic component form would let a fabric hold anything; the editor only offers free switches, and the usual names (-sw1, -sw2) make a pair in one click |

## 12. Decisions of 2.1

| Decision | Why |
|---|---|
| The inventory (subnets, VMs, containers, volume groups, statistics) is read at each reading of a Prism Central, each part on its own; a part refused keeps what was read before | A Viewer account, an older Prism or a missing licence can refuse one API: the others still come, and a bad night never empties a page |
| The project of a VM comes from the v3 list (`POST /api/nutanix/v3/vms/list`), the owner from v4 IAM, then v3 | The v4 VM has the owner's id but no project; the v3 list is a read, allowed to the Viewer role, even though it is a POST |
| VMs are kept in a setting per cluster, served by `GET /api/clusters/{id}/vms`, not in the state | Thousands of VMs in the state would slow every page; the VMs view asks for one cluster when it opens |
| Subnets from Prism are compared, never added by themselves; a match by range adds only the cluster's name for it (`subnet.aliases`) | The same VLAN often has another name on each cluster; Network keeps one subnet per range, and the admin decides |
| A VLAN without addresses is kept apart (setting `vlans`), not as a subnet | A subnet needs a range: everything in Network (IPAM, scans, conflicts) counts on it |
| The map by levels is laid out in the page from what the components say (`meta.pc`, `meta.vc`, `meta.region`, the dependencies), with no new table | The levels follow the window's width; the same data still draws Map, Tree and List |
| The clusters shown at the top level are chosen by width, one more at a time to the Prism Central that hides the most, its AHV clusters and each vCenter in turn | Every Prism Central and every vCenter shows something; the rest is one click away (+N more) |
| VPC traffic is drawn from the VPCs of Administration, VPCs and overlay, read-only for users unless admins hide it (setting `vpcflows`) | It explains the network people use; what a VPC is made of is not secret, and an admin can still keep it for admins |
| User name and Password next to Open use the vault account linked to the component's row in Environments, through the vault's reveal, cleared from the clipboard after 30 seconds | A browser cannot fill another site's form; the vault's rules (who sees it, approvals, Activity) stay the only way to a password |

## 13. Decisions of 2.2

| Decision | Why |
|---|---|
| IT Factory everywhere (screens, package `itfactory`, paths `it-factory`, PostgreSQL `itfactory`, images, chart, metrics, units); 2.2 is installed new, with no import | Jerem, 15 and 16 December: one name, and a new server on his lab and on his company lab |
| The label that derives the keys is `it-factory`; no backup file, token or key of an older name is read | Nothing is imported (Jerem, 16 December): code kept only for old data would be code to keep safe for nothing |
| Migration 0015 stays in the chain as written | A migration already written is never changed: every database goes through the same steps |
| VM traffic comes from syslog (Security Policy Hitlogs), not from the API | Jerem, 15 December: Prism Central 7.6 has no public API for its flows yet |
| The flow receiver is its own container (the IT Factory image, another command), on the database network, without the master key | It must listen on a published port all day; a fault there never stops the web application, and it can read no secret |
| The receiver checks the senders itself | Docker publishes ports past firewalld: a zone rule would not hold |
| Totals by hour and by day, never lines; at most 100,000 different totals a minute, the rest folded and counted | The volume of 10,000 VMs (up to 17,000 lines a second) stays small and steady |
| ZTF runs in a container of its own (profile `ztf`), built from ZTF's own Dockerfile at a pinned tag, with a job server in the Python standard library; never the Docker socket, no published port, a token on an internal network | Jerem asked for ZTF with Docker; the socket would make the container root on the host |
| Passwords of a ZTF run go in a variables file in memory, never in `input.yml` or the state; a password written in the files is refused; the log masks them | ZTF reads `{var.*}` from `--var-file`; the state is kept for months, the variables only for the run |
| The AWX step is removed; a form or demand that still holds one keeps it, shows it as removed, and never runs it | AWX has had no release since July 2024 (Jerem, 15 December). Data is never dropped (P7): an old step is shown with the reason, and the form must be changed before it is saved or published. Ansible, OpenTofu and ZTF come back as one step kind, An automation script, run by the add-on `it-factory-runner` (planned) |
| The demo is the real interface replaying recorded answers of a sample lab, in a window of its own; the browser answers every call, only `/api/demo` reaches the server; an admin gets both views, a user only hers | Jerem, 15 December: the demo must show the Administration and configuration pages as they are, opened apart from the interface. A hand-made copy drifts from the real pages at each version; a recording made by the tests (`tests/make_demo.py`) through the real API stays true. Answering in the browser means a click in the demo can never change real data |
| The recordings live in `itfactory/demo/`, read by a route that needs a sign-in, not in `static/` | `static/` is served to anyone; the admin view is only for admins |
| Docker keeps everything on a second disk mounted on `/data` (`data-root: /data/docker`), with `nofail` in fstab and `RequiresMountsFor=/data` on Docker; the nightly backups stay on the system disk | Jerem, 15 December: 4 vCPU, 16 GB, 30 GB for `/`, Docker on `sdb` `/data`. Without the wait, a missing disk would let Docker start on an empty folder of `/` and IT Factory on an empty database; with `nofail` the server still starts, so it can be repaired. Backups on the other disk survive the loss of either one |
| Ask for a subnet hands out only subnets an admin marked free; IT Factory never computes a range or a VLAN | Jerem, 15 December: people cannot know the VLAN or the subnet, and about 100 VLANs are already on the switches; a subnet handed out from them already works on the network |
| People choose a region (the region of a Prism Central), then its clusters; stretched means two to four regions, each site in a region of its own | Jerem, 15 December: the location first, then the clusters to apply it to; two production sites, and a witness site or a cloud. The region already exists for the map by levels (2.1) |
| A stretched subnet is defined by an admin (two sites, their clusters, how) and is never proposed for a one-site demand; the team can still choose any free subnet by hand | Stretched subnets are scarce: kept for those who need them. Choosing by hand is recorded on the demand |
| The fit is the smallest free subnet with room for the machines and a fifth more (its size less network, broadcast and gateway), reaching every cluster chosen | Small subnets are kept for small needs; the fifth is room to grow |
| A free subnet takes no address, and is marked free only with none taken; Release only when no address is taken and Prism shows no VM in it | Free must mean free: a subnet given to someone else must never hold another team's VMs |
| Give creates the subnet in Prism through the Prism Central of each cluster, with a vault account that opens without approval; a subnet with the same VLAN already on the cluster is left as it is | Jerem, 15 December: give it and create it. One account for all the Prism Centrals, read from the vault at each call, never written on the demand or in Activity. Already there is not an error: the team may have made it by hand |
| A cluster that fails does not stop the others; Create in Prism again retries the failed ones only, and refuses while one is still running | A request id goes with each POST and is sent again on a 429 or a 503, so Prism Central never makes the subnet twice |
| What the form asks for the choice is kept in clear (`demand.ask`: environment, sites, clusters, machines); what people wrote stays in the encrypted answers | The team's list of fits is computed from it; cluster names and counts are not secret, the text people write may be |
| PostgreSQL is sized with `ALTER SYSTEM`, not with options of its command | The streaming replica sets its own command in an override; settings kept with the data reach the replica too |
| Each tuning change keeps the file it replaces, and `tune-rocky.sh undo` puts them back | Every change on the server has its undo, as in the development course |
| AD passwords: Change (delete the old value, add the new one in `unicodePwd`) with the person's own password, never the read-only account's rights; reset and rotation through an account of their own, limited to OUs, never on members of protected groups | AD checks the current password and its own rules on a Change; a reset needs a delegated right, which the read-only account must never have |
| An expired password (AD codes 532 and 773) is changed at sign-in only when an admin turns it on; otherwise the sign-in says to change it in Windows | Some sites want every change to go through Windows |
| A cluster to deploy is a definition (`cluster_def`): one block, its addresses held in Network under the names of its parts; a booking of it is never shared | The addresses must stay free between bookings; a deployed cluster belongs to one person for the dates |
| The method is set per cluster: Foundation VM (`/foundation/image_nodes`), Foundation Central API (`/api/fc/v1`), or ZTF (`fc_v1_imaging`) | Jerem, 15 December; Foundation Central images without IPMI, the Foundation VM through IPMI |
| The end of a booking destroys the cluster from its first CVM over SSH (`cluster stop`, `cluster destroy`), for every method | ZTF 2.1.1 cannot delete what `fc_v1_imaging` made, and Foundation Central's DELETE removes only its own entry |
| The certificates of the BMCs and of each new Prism Element, and the SSH key of the CVM, are kept as first seen; a later different one is refused | They are self-signed; checking them against the first one seen keeps the passwords away from another machine |
| Every run is a thread whose steps are saved at once in the booking (encrypted); a run silent for 15 minutes is shown as stopped by a restart | Imaging takes hours; the page follows it, and a restart of IT Factory never leaves a run said to be going on |
| The new password of admin goes into the vault (`admin`, for `Prism Element <cluster>`, admins only) and into My secrets of who booked; it changes again when the cluster is kept | The person gets the cluster without seeing other secrets; the booking really ends |
| The passwords of `nutanix` and `root`, ZTF on a runner VM over SSH, and the registration with a Foundation VM or Foundation Central stay by hand in 2.2 | Not checked against real nodes yet; each is a later step |
| Add-ons are turned on and off through the updater, as updates are: a request file with the add-on and on or off; the updater runs only the setup script of that add-on, from a fixed list | IT Factory never gets the Docker socket (P2); a command typed in a page is never run as root |
| The updater shows IT Factory five lines of `.env` (the Compose profiles, the address and port of Flow logs, the ZTF images), never a password | The page must say what runs and where; `.env` also holds secrets |
| The Dependency map opens on three views; the older ones stay under Other views | Jerem, 15 December: one picture with every link was not readable, and dependencies must be told apart from the physical infrastructure; nothing that worked is taken away |
| VMs are never boxes on the map; a VM made a component when an admin ticks it is a component of type VM that needs its cluster | 10,000 VMs on a map is no map; the few that matter become components |
| The pages of a cluster and of a VM open on top of the page in use, from anywhere | Jerem, 15 December: a side panel was missed in a narrow window |
| Each VM's address goes in its subnet marked `VM, from <Prism Central>`; an address taken by hand is never changed, a marked one whose VM is gone is released | Network shows what really uses an address, and the person who took one keeps it |
| Protection domains are asked to Prism Central, which passes the call to each Prism Element (`proxyClusterUuid`) | One account and one address per Prism Central; no password of each Prism Element to keep |
| Overlay subnets from Prism are offered, ticked and added with the same checks as Add a VPC; nothing is ever changed in Prism | The same rules whatever the source (a routed range never on top of the physical network) |
| VM traffic groups addresses by the AppType category of their VM, else the component that has the address | Categories are how Prism Central groups VMs, and how Flow policies are written |

## 14. Decisions of 2.3a

| Decision | Why |
|---|---|
| A moving address from the first install, held by Keepalived on the IT Factory server itself (`state BACKUP`, `nopreempt`, a check of `/health`), even with one server | Jerem, 16 December: the DNS name and the syslog of Prism Central point to one address that never changes when servers are added (2.3b), removed or lost |
| Long jobs are rows of the table `task`, with a lease: a beat at least every 20 seconds, lost after 3 minutes; each minute every server marks lost rows in one `UPDATE ... RETURNING` and repairs or takes them over | Several copies on one database must never run a job twice nor leave one "running" for ever; the row is also what the progress bars and Running tasks read |
| A job that may have sent something (an automation run, a deployment) is never restarted by another server: it is stopped at its step, with Continue where it is safe | Running a creation twice in Prism or Foundation is worse than stopping; reads (scans, Prism readings) start again |
| Requests for the updater of a server go through the database (`relay_file`, the task row), each server writes its own requests and reads back its own statuses | Each server has its own updater and folder; the page that asks may be served by another server |
| Pages that change IT Factory itself form a third view, Maintenance, for one directory group (a phone code at each sign-in) and the local accounts; the server checks the right on every route | Jerem, 16 December: a separate Maintenance view for the deployment, updates and recovery pages, chosen by maintenance admins only |
| Named local accounts, each with its own phone code; the emergency account keeps none | A way in when the directory is down that still names the person in Activity |
| The numbers of the server are read from inside the container (`/proc` of the host, the container's own cgroup, `pg_stat_io`), never through the Docker socket; each server writes one setting a minute | The socket would make the app root on the host; one setting per server keeps the page and `/metrics` true whichever server answers |
| Failures of jobs are given for the last 24 hours (gauges), not as counters since start | Finished task rows are kept 7 days and copies restart: a counter would go down; a gauge per day is true on every server |
| DNS namespaces: a small DNS client of IT Factory's own (PTR, A, SOA over UDP), lab addresses only | No new library in the image; a public resolver would send the names of the lab outside |
| Flow logs senders can also be written in the firewall of each server (`DOCKER-USER`), off by default, through the updater | Docker publishes past firewalld; the receiver's own list stays the check, the firewall only adds a drop before it |

## 15. Decisions of 2.3b

| Decision | Why |
|---|---|
| The page never runs SSH or Docker: each action of Deployment and recovery is a request to the updater of the server that holds the moving address, one op of a fixed list, its values checked by pattern in the updater and again in `scripts/ha.sh` | The app container stays without root, the Docker socket or a shell; a request from the page can only be what the list allows |
| One SSH key for the servers (`it-factory-servers`, ed25519), made by the app, sealed in the vault and root only on each server; a new server's `sysadmin` password typed once, through a one-shot file in a tmpfs that `ha.sh` reads and removes; a sudo rule for `/usr/local/sbin/it-factory-ha` only; password sign-in over SSH off once the key works | A typed password is never kept nor logged; a stolen key reaches IT Factory's own script, not a shell as root |
| Host keys read first and compared by a person with the console of the VM before they are trusted (pinned in `known_hosts`) | The first connection to a new VM is the moment someone could stand in the middle |
| Three servers: PostgreSQL 18 under Patroni with etcd on the same three VMs (Compose profile `ha3`, the network of the host), synchronous mode (not strict), failover priority itf-1, itf-2, itf-3, pg_rewind; TLS everywhere with a CA of IT Factory's own (key usage and key identifiers set: Python 3.13 checks them strictly) | No extra VM and no outside service; no confirmed change lost when one server is lost; Jerem: itf-2 takes over before itf-3 |
| IT Factory reaches its database through SQLAlchemy's list of hosts with `target_session_attrs=read-write` and short timeouts, not through a proxy | The app finds the primary by itself after a failover, with nothing more to run or to lose |
| A server added again starts from empty etcd and PostgreSQL files (`ha_fresh`); Patroni's settings are reloaded server by server | Found on the real cluster: an old member's data and one reload for all stopping at a removed member |
| Updates go to this server first, then to each other server one at a time, each one going back to its own version when it does not start | One upload for all, and never every server down at once |
| Every server to your own PostgreSQL in one move: each server checks first that it reaches the new database, then the copy, then each server; a server lost on the way is left out | The page checks from one server only, and pg_hba.conf often lets in one address; a server without its etcd majority cannot write, so leaving it out is safe |
| The logs zip is made by a service of its own (`updater.py --logs`), masks secrets before anything leaves a server, and never reads the master key, private keys or the database | It must answer while an update runs, and a zip of logs is sent around |
| Restore to any minute (pgBackRest) is not in 2.3b: delivered when finished, in a later letter | Jerem, 16 December 18:51: deliver what is finished, then the map sample |

## 16. Decisions of 2.3c

| Decision | Why |
|---|---|
| The map of the whole company is drawn from places kept in IT Factory (`place`, `place_link`: region, site, room, row, rack, and the lines), with virtual sites made from the region text of each Prism Central until an admin writes them | One map from the world to a port, even before anyone describes the places |
| The map is cut on the server for each person: an admin sees everything; a user sees a VM when they are its owner in Prism Central or it is in their project, and a component of their team; anything else is a locked box with its kind only, and users get no rack nor port | The same map for everyone, with nothing of another team leaking through it |
| Recovery plans are read from both Prism Centrals and shown once; IT Factory writes them only after another person approves a request, from a dry run shown before (v3 recovery plans, which v4 has not; v4 categories and protection policies with If-Match), and never removes anything | Prism Central stays the place of record; a plan is a promise to the business, so two people agree on it |
| Each subnet of a VM in a plan has its pair on the other site (stretched, the same, or chosen), and a test subnet `test-<name>` on its own VLAN | Every plan maps every subnet of its VMs, and a test failover never touches production |
| NDB is read with a read-only account at each automatic scan, never written | Its databases show on the map and their subnets are never offered as free |
| The Business right gives one view and nothing else: the server refuses every other address for a person with only that right, and the state it sends carries no vault, component or network data; a business use case is a project request with its own fields (`project_request.use`) | Business people see what they need without any of the lab's secrets |
| The break-glass file is one HTML page made in memory: AES-256-GCM under a key made from its own password (PBKDF2-SHA256, 600,000 rounds, as WebCrypto has no scrypt), decrypted in the browser, its Content-Security-Policy allowing only its own script and style by hash; a maintenance admin with a fresh phone code makes it; the server keeps only the list of accounts and a mark of their passwords | It must open when IT Factory is gone, offline, and give the server nothing new to protect; the marks say when the file is out of date |
| Check what people paste runs on the server (`lint.py`), as people type and again on save, with checkers shipped in the image: PyYAML (safe load), the cloud-init schema kept in `itfactory/data`, bash -n and ShellCheck (the `shellcheck-py` wheel), lxml with no DTD; a text is never run | Nothing leaves the lab, and the server decides, not the browser |
| A secret found in a pasted text is refused, except in New form from a sample, which replaces it with `{{vault.password}}`: the password of the step's vault account, in a body or a header only, masked wherever a call is shown | A form never carries a password typed by someone; the vault stays the one place of secrets |
| Restore to any minute, the failover drill, the UML and the PowerPoint move to 2.5; the read-only server stays in 2.4 | Jerem, 17 December 08:05 to 08:12 |

## 17. Decisions of 2.4a

| Decision | Why |
|---|---|
| Security keeps every source in one model (`sec_source`, `sec_policy`, `sec_rule`, `sec_group`, `sec_member`, `sec_workload`, `sec_change`; migration 0024), filled in 2.4a by Nutanix Flow at each reading of a Prism Central; its rows are replaced at each reading and what changed is kept apart (`sec_change`, and Activity: Security rules changed) | Kubernetes (2.4c), NSX and the clouds (2.6) are more sources of the same model, not new pages; a reading never leaves half of a policy |
| A group of categories is read as Flow reads it: a VM is in it when it has one of the values named for each key; a rule's tier is its secured group, the application is what every rule's group shares | The map says exactly which VMs a rule reaches, as Prism Central enforces it |
| The Map shows a VM's own rules, isolation both ways, and the rules of other policies that name it at their far end, seen from its side; two rules on the same pair and ports make one line; Allow all and a policy in Monitor are said by Anything else, not drawn as lines | What may reach a VM and what it may reach, on one screen, without a line for every rule of every policy |
| Seen traffic comes from Flow logs totals (`flow_hour`), laid on the most specific line that lets it through; a flow no line explains becomes a line of its own, blocked or not | Prism Central gives no traffic API: the hit logs it sends over syslog are the source (2.2) |
| The map is cut on the server as the map of the whole company: admins and the Security right see everything; a user sees the rules that touch their own VMs, another team's end as a locked box; the Security right signs in as a user and changes nothing | Security people read every rule without admin rights; users see their own protections |
| vCenter is read with REST for the inventory and the Web Services API (pyVmomi 8.0.3) for switches, port groups, VLANs, uplinks with CDP or LLDP, VMkernel adapters and datastores; the session is closed after each reading; a vCenter where pyVmomi fails still gives what REST gives | REST has no VLAN nor switch; one failing part never loses the rest |
| A vCenter cluster is added through the cluster form (platform vmware) after Look for clusters, each in a savepoint, and depends on its vCenter; a Nutanix cluster on ESXi is left to its Prism Central, which also reads its CVMs and VMs; the VMs of a vCenter cluster are kept in the shape of Prism's (`vms:<cluster>`) | One way to add clusters, checked as by hand; one source of VMs per cluster; every page that shows AHV VMs shows vSphere VMs |
| NSX, the clouds' own rules and edge firewalls come in 2.6; Kubernetes in 2.4c | Jerem, 17 December 14:00, 14:06 and 15:47 |

## 18. Decisions of 2.4b

- **Two keys.** The vault (account passwords, SSH private keys, My secrets, `account.pending`, `demand.handout`) has its own key once a maintenance admin gives it one. A value starts with one byte that says which key sealed it (0x01 master, 0x02 vault) and four that name the key; values sealed before open as before. The move is one transaction. A master key change leaves the vault values as they are. Backups name their vault key; the break-glass file carries both keys.
- **Key shares.** An unlock key cut in three shares, any two open (Shamir over GF(256)). An X25519 pair derived from it seals a copy of both keys kept in the database (the setting `escrow`, sealed again at each key change: the shares stay good). IT Factory keeps the public part and a fingerprint of each share. A share is `ITF<n>-` and 15 groups of 4 signs of a 32-sign alphabet without 0, O, 1 and I: 256 bits and a 44-bit check, so a mistyped sign is caught.
- **Opening a read-only server from the primary.** It makes a one-time pair in memory, X25519 and ML-KEM-768, and shows a 64-bit fingerprint (`7F3A 91C2 · 5D0E 44B8`). The primary seals the keys to that pair (HKDF-SHA256 over both shared secrets, AES-256-GCM), after a maintenance admin compared the fingerprint and gave a fresh phone code; the answer reaches it through its copy of the database. A copied answer opens nothing elsewhere.
- **Its asks are signed with its own Ed25519 identity key**, made on it when it is added, the public part kept on the primary: in place of the client certificate of the design, the same proof without a second PKI to run. Each ask and each report carries its time: more than 5 minutes off is refused.
- **The keeper** is the same image, `python -m itfactory keeper`, in a container with no network (`network_mode: none`), a read-only disk, memory locked (`ulimits memlock`) and no core dump; IT Factory talks to it over a Unix socket in a tmpfs volume, one JSON line a request. IT Factory never holds the vault key on a read-only server.
- **What a read-only server writes** goes to a local database of its own (sessions, pending sign-ins, sign-in counts, Activity, SSO states: SQLAlchemy binds); anything else a request would change is dropped before it reaches the copy, and every change is refused by `signed_in`. Its copy is read as `ro_<name>`, a role with replication and reading only (`itfactory_ro`); the primary's `pg_hba.conf` lets it in for replication only.
- **The alarms** are computed by the primary from the reports (every minute): a banner for admins and maintenance admins, one Activity line (and so syslog) per change of state, and `itfactory_readonly_vault_seconds_left` and `itfactory_readonly_locked`.
- **Left for later:** a read-only server on three servers (a Patroni member with `nofailover`, `nosync` and `noloadbalance`) and on your own PostgreSQL, once tried on the check cluster; following a new primary after a failover is done by adding it again.


## 19. Decisions of 2.4c

- **Kubernetes is one more source of the Security model of 2.4a**, not a new page and not a new table: a cluster is a `sec_source` of kind `k8s`; each Deployment, StatefulSet, DaemonSet, Job or lone pod is a `sec_workload` (its pods' addresses, the labels every pod of it has, `namespace: <ns>`, and the labels of its namespace as `ns <label>: <value>`); a NetworkPolicy is a `sec_policy` of kind `netpol`, each of its ingress and egress items a `sec_rule`. Every namespace is a group, so Go to finds one that no policy names. The rows are replaced at each reading and the changes kept as for Flow.
- **A NetworkPolicy is read as Kubernetes enforces it:** a pod selected by a policy of a direction is closed in that direction to all but what the policies allow; a pod no policy of a direction selects is open in that direction. The Map says it with Anything else: `Blocked: default-deny in shop`, or open. `namespaceSelector: {}` is the far end Every namespace; an `ipBlock` is a subnet, `0.0.0.0/0` any address; an address IT Factory knows is named.
- **Read-only by design, checked by the cluster itself (decision 14):** IT Factory gives the YAML of a ClusterRole with get, list and watch only, and before adding a cluster asks it with `SelfSubjectRulesReview` what the account may do; an account that may read Secrets or ConfigMaps, exec, or change anything is refused. The token is a restricted vault account (`k8s-<name>-read`), opened only by the reading. HTTPS GET only (the self-reviews are POSTs that change nothing), through the HTTP client of Prism, with the cluster's own CA or a published one; paged by 500, 20,000 pods at most a cluster.
- **Calico, Cilium and AdminNetworkPolicies are counted, not drawn, in 2.4c**: their rules are not NetworkPolicies, and drawing them half would mislead.
- **No traffic for pods:** Flow logs see VMs. A cluster's lines get no seen traffic and are never marked unused.
- **Who sees Kubernetes:** admins and the Security right. A pod has no owner in IT Factory, so users see none.
- **Clouds (decision 13):** typed and kept in 2.4c; no cloud API is called and nothing leaves the lab. `cloud_account` holds both the company's accounts (no owner) and a person's own (their login as owner); a subnet names its account (`subnet.cloud`); an account sits on a site of Places and links. Of a person's own account the admins see only that it exists: provider, the first id, owner, last change (decision 9). Approving an offered account makes it a company account seen by admins only, its keys left in its owner's My secrets.
- **Kubeconfigs (decision 15):** a kind of My secret (`personal_secret.type = 'kubeconfig'`), sealed whole with the vault key; what it says without its secrets (clusters, contexts, users and how they sign in, the ends of its certificates and CAs) is kept beside it in `public`, and the nearest end in `personal_secret.expires` for the reminder. An `exec` command is kept as text and never run; IT Factory never reads a cluster with a person's kubeconfig. On a read-only server it opens as a password does, through the keeper.
- **Migration 0026 only adds:** `cloud_account`, `subnet.cloud`, `personal_secret.expires`.
- **Asked, version to choose:** Kubernetes inside the Dependency map (Jerem, 17 December 19:05): chosen as 2.4d (section 20).


## 20. Decisions of 2.4d

Kubernetes inside the Dependency map (Jerem, 17 December 19:05 and 19:25: "As an administrator, I would like to see the cluster, the nodes, where they are plugged and their usage (cpu/memory/csi/cni) but as a dev I want to see namespaces, communication between them, communications between pods"; screens 17 to 19 of the 2.4 sample, "perfect" at 19:45, "Ok for all" at 19:47).

- **One more level of the map, `Cluster`, from the reading of 2.4c:** the reading also keeps an inventory of the cluster (its nodes, pods with their node and requests, Services, storage classes, volumes, claims, CSI drivers, the CNI from its DaemonSet, the metrics of metrics-server) as the setting `k8s:<source id>` (`k8sinv.py`). No migration, and nothing is asked of the cluster when a page opens. The YAML of the ClusterRole grows (nodes, persistent volumes and claims, storage classes, CSI drivers, `metrics.k8s.io`), still get, list and watch only; each new list is optional, so a cluster with the YAML of 2.4c is still read.
- **Where a cluster runs is found, not typed:** each node's InternalIP among the VMs Prism Central reads gives its VM, the AHV host it runs on and that host's switch ports (as for any VM); the site of those AHV clusters is the cluster's site. Without a match, a component of kind Kubernetes with the cluster's API address or name places it.
- **Two views, cut by the server:** **Nodes** for admins and the Security right only (the infrastructure); **Namespaces**, and one namespace with its workloads and pods, for everyone who may open the cluster. Lines are what the NetworkPolicies allow (the rules of 2.4a), drawn between namespaces, and between workloads inside one; a namespace no policy closes is open (amber); `namespaceSelector: {}` is the end Every namespace. A line names its policies, which open in Security.
- **A team owns namespaces (decision 16):** an admin gives a namespace to a team (`k8s_teams:<source id>`, Activity `Namespace given to a team`), or the label `team=` of the namespace names the team (any case, hyphens for spaces); the admin's choice wins. A person sees the namespaces of their teams in full, in the map and in Security; the namespaces of other teams are locked boxes that say only their team; `kube-system`, `kube-public` and `kube-node-lease` are named for everyone. This replaces "a pod has no owner, so users see none" of 2.4c. A person sees a cluster, and its site, when their team owns one of its namespaces.
- **No seen traffic between pods yet:** Kubernetes does not give it; it comes with Hubble (Cilium), when Jerem says it is on. The map says what is allowed, not what flows.
- **Never more than reading:** no exec, no logs, no Secrets; a pod's image and requests are shown, its environment never.
- **The subnet of an address is the narrowest** that holds it (`companymap.subnet_of`): a /26 of LoadBalancers inside a /24 names the /26.


## 21. Decisions of 2.4e

Found on 18 December, before Jerem's first install of 2.4 on an empty server (he had installed none of 2.4a to 2.4d).

- **Ready-made wheels only in the image, with one exception:** the Dockerfile installs `requirements.txt` with `--only-binary=:all:`, so nothing is compiled on the server and every install gets the same files. pyVmomi 8.0.3.0.1 (2.4a) is published as a source package alone, so that install found no version of it and the build stopped: 2.4a to 2.4d could not be built. It is now built from its source (`--no-binary=pyvmomi`), pure Python, with `setuptools` and `wheel` taken from the same index. The tests and CI install without that rule, which is why they did not see it.
- **Kept in step by a test** (`tests/test_2_4e_image.py`): a package marked "a source package" in `requirements.txt` is the only kind allowed after `--no-binary` in the Dockerfile, and the guide names what its build needs. Checked in the workspace: the Dockerfile's exact `pip install` on Python 3.13 installs every package, and every module of `itfactory` imports with those packages alone.
- **Two files per version** (Jerem, 18 December 10:19: "each time a new build or version, you give a .update file and full package (for a new install)"). `it-factory-X.update` is the Git bundle of the version's commits since the version before (`main vX ^vPREVIOUS`); it is still signed on Jerem's PC by `sign-update.sh` before the browser takes it, since the signing key never leaves his PC. `it-factory-X-full.bundle` holds `main` and every tag, so a new install, or a repository several versions behind, needs nothing else. Signing a `.update` file in one command is proposed for 2.5 (`todo/2.5.md`, section 8).
- **pyVmomi stays at 8.0.3.0.1** (it matches vSphere 8.0 U3, decision of 2.4a). The 9.x versions have wheels, but they come with VCF 9; moving to them is a choice for later, with a real vCenter to read.

## 22. Decisions of 2.4f

Found on 18 December during Jerem's first install of 2.4e on an empty server (`jmoitfact-01`, `emeagso2026.local`). 2.4f is the last version of 2.4 (Jerem, 13:13: "finish the fixes for 2.4 and after will move on 2.5 only and 2.4 will be archive"): what the install turns up next goes into 2.5.

- **One certificate check for every call.** The directory gave ldap3 a protocol version, so ldap3 built a bare TLS context of its own, which did not accept a published sub CA as the end of a chain. `web.tls` (every HTTPS call, and the Certificates page that said "Calls to it will work") did accept it: `VERIFY_X509_PARTIAL_CHAIN` is on by default since Python 3.13. The directory now wraps its sockets with `web.tls`: the public CAs that come with the image and the published ones, the strict mode off for private CAs, the name still checked by ldap3 as before. The one exception left is PostgreSQL: libpq cannot stop at a sub CA, so a database on another server needs its root CA published, and the move says so.
- **The VRRP password has 8 characters.** Keepalived takes 8 at most, and its config test refuses a longer one; from 2.3a `ha.sh vip` made 12, so a new server got no moving address. An existing password is cut to its first 8 characters, the same way on every server, so a group keeps one password.
- **Test connection of a directory** zipped four steps with three results (`strict=True`, 2.2), and the tests of 2.2 never pressed it. Its four steps are now tested with played servers, and on a real Samba AD.
- **The way back to First start** is a bar above the page a step opens, kept until the admin goes back: the assistant stays the place that knows the order, and the pages stay as they are.
- **Look at its certificates** on a directory's certificate error, as Prism has had since 1.9a. From the directory form it opens in a new tab, so the form and its typed password stay as they are. A StartTLS directory is read on port 636, where a domain controller sends the same certificates.
- **The code lives on GitHub,** `jerem-nuta/it-factory`, private (Jerem, 18 December 12:04): the server reads it with a deploy key without write access, and Jerem's PC pushes with his own key. GitHub Actions runs the checks and the tests at each push, and builds the image for each tag.

## 23. Decisions of 2.5a

IT operations (Jerem, 18 December 09:53 to 11:00; fifteen screens shown before any code, and again after his two changes).

- **One page, IT operations, in Administration only** ("Instead of using prism change, give a name like IT OPERATIONS (but currently only in administration view)"). Eight operations, each with a **Start** button. `itopsplan.py` plans: it reads the last readings, asks each Prism Central what it has now, and gives steps, checks and problems; it writes nothing. `itops.py` keeps a change (table `prism_change`, migration 0027: its steps as JSON, the texts people write sealed) and writes its steps in order, in a task (2.3a). The plan is made again at the last button: the browser never says what to write.
- **A step can always be written again.** Every object is read first and written whole with its ETag (`If-Match`), each request with its own `NTNX-Request-Id`. A create looks for its name or its VLAN first, a delete looks at what uses the object once more. A Prism Central that does not answer is asked again after 10, 30 and 60 seconds; then the change stops, says at which step, and goes on from there.
- **The approval is an option, off at first, for each environment** ("just add the approval as an option first (not mandatory). For each environment we can define if we need an approval or not"). What waits where it is on: a delete, Monitor to Enforce, VMs taken out of a policy or a plan, a new recovery plan. Any other admin answers, never the asker, never the emergency account. A change waits at its first step that needs it; the steps before run at once. The environment is looked up at the last button: the category `Environment` of a VM or else its cluster, the environments of a subnet in Network or else its clusters, the VMs of a policy or a plan; one environment that needs it is enough. Turning it off waits for another admin too. `person.role` keeps the right of each person at sign-in, to know if another admin exists.
- **Names:** Prism Central renames a subnet in place; the recovery plans map a subnet by its name, so each one that does is changed in the step just after. It refuses to rename a container of an AHV cluster: IT Factory creates the good one, moves the disks (`migrate-vm-disks`, one VM at a time), then deletes the old one. Nutanix does not move the disks of a protected VM: it leaves its policy for the time of its own move. The old names are kept 30 days.
- **A new security policy starts in Monitor.** Its rules are proposed from Flow logs (14 days); an address with no name is never ticked by itself, and four addresses or more of one range that do the same make one line for the range. Monitor to Enforce asks an answer for each flow no rule covers; Back to Monitor needs no approval.
- **What is deleted can be made again:** the settings read just before are kept in the change.
- **People ask, a manager approves, an admin writes** (`itopsask.py`: a security policy, a storage container, copies). A person sees only their own VMs; the machine of another team is locked as in Security, and the page gets a keyed fingerprint in place of its address. The admin opens the operation filled in from the demand; the demand is done when the change is written.
- **The Nutanix API in one table** (`ntnxapi.py`: 32 calls, tested with v4.0). Nutanix keeps v4 calls compatible in every later v4, so only the number in the address can change: each Prism Central is asked its version (`OPTIONS /api/<area>/unversioned/info`), and the number changes only when v4.0 is gone there. A new family (v5) stops the change with a clear message. IT Factory does not change its own code (asked by Jerem, 10:58): the code that writes in Prism Central comes only in a signed update. `tools/nutanix_api.py` compares Nutanix's own packages with what IT Factory uses, for a weekly job.
- **The tests** use two stand-in Prism Centrals (`tests/fakepc.py`) that refuse any body with a field, a type or a value that Nutanix's v4.0 packages do not have (`tests/nutanix-v4.json`). `python -m itfactory prism-check` tries every address on the real ones and changes nothing.
- **Recovery plans stay on the v3 API** in 2.5a: v4.2 has them, for a later letter.
- **A reading adds what it finds** (13:39: "when we add a vcenter or prism central can you add all the elements that you will get from the scan automaticaly ?"). `adds.py`, with one tick, on at first for a new source. It goes through the code of the pages that add by hand (Look for clusters, Network From Prism, VPCs and overlay), so the checks are the same, and each refusal stops its own line only. It only adds. The setting `adds:<component>` keeps what each source offered once: what an admin deletes is not added again. A source read before 2.5a keeps what it was told, because a subnet added to Network is seen by every user. A vCenter gives no range with its port groups: IT Factory takes it from the VMkernel adapters of the hosts (address and mask) and from VMware Tools (address and prefix, default route), never from a guess.
- **The NDB block is on an NDB server only** (13:50: "ndb is not a component of prism central or prism element so it should be here"). The two views he proposes, Management and Application, come after 2.5a, with a sample first.
- **Every version at the moment a component is added** (14:55: "the versions of prism central or others components is not added automaticaly when we add it"). The save of **Add a component** reads the Prism Central, the vCenter or the NDB; First start and Look for clusters apply the versions and the VMs of the same reading, in place of the next one. Each version keeps who gave it (`meta.vby`: from Prism, from vCenter), and a version typed by hand keeps its place until a reading gives another one.
- **The floating IPs are read too** (15:26: "Why not import ?"). Prism Central names the card of a VM or a private address: the reading finds the address and the name of the VM, and keeps neither the card nor a floating IP that goes nowhere. A new one is added to its VPC by itself; one that goes to another VM now is shown in From Prism and changed on request, as every reading adds and never changes. The paste of the Import tab stays for NSX and for a Prism Central out of reach.
- **Only machines stand in a rack** (14:50: "only components physical can placed on a rack. CVM is virtual machine so in this case it stick to a specific node"). `companymap.World.stands` says what a component is: a machine, a node, a VM, a group, or something virtual. The place of a CVM is the one of its node, the place of a VM the one of its cluster. Nothing was moved in the database: a VM put in a rack before 2.5a takes no unit.
- **A copy is late at the time of the reading, not now** (14:57). The age of a copy was counted up to now, so a policy of one hour looked late as soon as the last reading was older than one hour. The page says both: the age at the reading, and when the reading was.
- **One stage of a recovery plan, one category.** Nutanix does not document what a stage does with two categories in one map (either of them, or both). A plan made by tier gets a category of its own for each stage (`RecoveryPlan: rp-x DB`), so a VM can also leave the plan without leaving its tier.
- **The start order follows what a component is, then its dependencies** (15:15: "first power, then network components, then nodes (esxi, ahv..) , depending the environments the cvm for nutanix, then the cluster then the vms"). With the dependencies alone, what had no link started first: a node whose switch was not known started with the switches. `frontend/src/startplan.js`: ten stages, the links order the inside of a stage, and a link that goes against the stages is said. A cluster needs its vCenter or its Prism Central **with limits**: its VMs run without it.
- **A cluster is one line in the list of Components** (15:10: "do not show all the sub components automaticaly"); a search looks in the parts.
- **One page for a component, for everybody** (15:23): the name opens it, Edit opens the form in Administration, and the page goes back to where it was opened from.
- **The menu of Administration is in groups** ("it starts to bit too much entry in administration, can we regroup some elements together ?"): nine entries in place of twenty-two, `frontend/tools/menus.py`. **Check a file** is in the main menu (15:37: "check a file is for all the users"): its route was open to everyone signed in already.
- **One update file for every server since 2.2** ("The update bundle must work from older versions too if possible"): the `.update` and the signed file continue from 2.2. `sign-update.sh FILE` takes the version out of the file and signs it without touching the files of the folder; the updater says when a file is not signed yet.

## 24. Decisions of 2.5c

- **One option for the approval, wherever an admin changes Prism Central** (Jerem, 18 December 16:28, about Disaster recovery: "Same option as it operations true"). `approval.py` holds it: the environments where another admin approves (the setting `itops`, chosen in IT operations, Settings), who can approve, the environment of a VM. IT operations and Disaster recovery both ask it. Off at first, so an admin's own request for a recovery plan is written at once; until 2.5a it always waited for another admin.
- **What a user asks is another matter:** it always waits for an admin, whatever the option says. The owner of a VM still takes it out of its plan alone, with a reason (16 December 13:44).
- **An admin who takes out the VM of someone else follows the option too.** Take VMs out of IT operations waits where the approval is on: the same act from Disaster recovery went through without it in 2.5a.
- **The environment is looked up when it counts**, at the last button and again at the answer, from the last reading: nothing is kept with the request, so a change of the option holds for the requests that wait. A request left waiting by 2.5a can be written by the admin who asked.
- **The number in the menu counts what others ask,** in SQL: it is read with every page, so it reads no VM.
- **There is no 2.5b.** Its content was ready in parts; Jerem preferred one version (17:59: "ok I will wait with 2.5c then").
- **What a reading finds exists, so it comes in** (17:39, two clusters "Cannot be added"; 17:57: "it should be added directly as there are no overlapping addresses"). `prism_import.fit` puts a cluster right before the form checks it: an address inside an IPAM pool is no overlap and is kept (good to know), a real clash is left out or renamed (to check). The form itself still refuses what a person types: there, the person can choose another address. The same code serves Prism and vCenter.
- **An id, not a name, says which one it is.** A cluster and a node keep the uuid Prism gives them (`meta.ext`), an ESXi host the id of its vCenter (`meta.vcsrc`): a component renamed by `fit` or by an admin is the same one at the next reading. Two Prism Centrals may each have a cluster of the same name.
- **Sources set before 2.5a are asked once**, from what their form lacks (no key `nets`, no key `add`): `routes/readings.py`, one button, one thread, the Prisms first because a vCenter only names the Nutanix clusters.
- **Categories given by themselves are a rule applied where components are saved** (17:22), not a call in each form: `tags.py` listens to the session before each flush, so a form, a reading and an import all pass there. What was given once is kept on the component (`meta.tagged`), so one taken off does not come back; a category renamed or deleted in Administration is followed (the setting `tags`). No new column: `meta.tags`.
- **DNS servers and domain controllers in Environments** (17:23): `envlines.py`, at Save of DNS and of a directory, and at the end of a scan. Each address is offered once (the setting `envlines`). The names come from Components and Network first; a resolver is asked for 3 seconds at most. What was saved before 2.5c is looked at by the thread of the automatic scans, never by the start of the server.
- **Port 389 alone is not a domain controller:** printers and storage answer on it. Kerberos (88) with LDAP is.
- **The certificate authority of a vCenter is read without trust and trusted by an admin** (17:42). IT Factory fetches `/certs/download.zip` from the server being looked at, at most 2 MB, keeps a CA only when its key signed the certificate, and shows its fingerprint. Nothing changes until **Trust it**: an attacker in the middle could answer with his own chain, and the fingerprint is what the admin compares.
- **Alien world is drawn, not saved** (18:04: "if not assigned create and add a component in "alien world" as default"). `companymap.World.on_map` gives a component with no site to a region and a site that only the map has. The other pages (Storage, Backup, Business) still say "no site".
- **A list is typed one value at a time** (17:08: "add a + to add a new value but not ip space and ip2"): one control for every box (`frontend/src/values.js`); a pasted list still fills its own boxes.
- **`clean.sh` has its tests in the repository**: a folder stands for `/`, with fake `docker`, `systemctl`, `iptables` and `ss`. `check.sh` says the version of the folder and of the app: on 18 December the server had 2.4e while 2.5a was believed there.

## 25. Decisions of 2.5d

- **A list is read to the number its source gives, or it is said to be cut** (Jerem, 18 December 21:34: "I think the api doens't return all the objects"). `pace.Calls` makes the calls of a reading: four at a time, a page refused for too many calls (429, 503) is asked again after the wait the source gives, and what each list gave is kept (`n` of `of`, and why it stopped). `prism._pages` compares with `metadata.totalAvailableResults`; Prism Central gives no order by itself, so a page read while objects move is read again. `prism._tell` never lets half a list take the place of a whole one read before. The limit is 20,000 objects of one list, said when it is reached.
- **What an account does not see cannot be found here**: Prism Central counts only what the account of the reading sees. The page shows the count, so that a person can compare it with their own.
- **Who uses a volume group is computed when a page asks, not at the reading** (21:29: "which one is used by which vms ?"). `volumes.Volumes` joins the last readings: the disks of the VMs, the iSCSI clients, the persistent volumes of Kubernetes, the names of NDB. The readings come at different hours, so nothing joined is kept. The volume groups are in a setting of their own for each cluster (`vgs:<id>`), no more on the component: a cluster can have hundreds.
- **"Not used" is said only when IT Factory can know it.** A volume of a Kubernetes cluster that is not read, a list that was cut, a Prism Central that does not give its iSCSI clients: the page says so, and no delete is offered.
- **The data of a volume group cannot be created again**, so its delete has no Create it again, and is looked at twice: at the last button, and just before the call.
- **Clean up goes by what was read whole** (19:43: "if it is inactive propose to delete things (globaly) and depending the approval global policy"): a cluster whose VMs were not all read says nothing. **Never an inactive protection domain**: on the cluster that receives the copies it is the normal state.
- **A name that another product looks for is not ours to change** (19:51: "nkp use subnet names and not UUID"). The category NKP puts on its VMs, the StorageClass that names a container and the network profiles of NDB say which names stay. A person can also lock a line, with the reason.
- **vCenter is written through its Web Services API** (20:40), with pyVmomi that the readings already use: the REST API has no call for a port group. A second vault account, chosen apart: the readings stay read only. A standard vSwitch is one for each host, so its port group is made host by host, and a change that stopped goes on from there.
- **The choices of New subnet are those of the window Create Subnet of Prism Central** (20:45): IPAM or none, external connectivity for VPCs with NAT or without, VLAN basic networking or the network controller. What the form leaves empty is left to Prism Central.
- **The systems of the VMs are tags computed from the words of the guest tools** (19:56), in IT Factory only (`osname.py`). Nothing is guessed: words that name no system give no tag, and a system chosen in vCenter is marked as declared.
- **NDB names its VM three ways**, tried in this order: the UUID of the VM, its address, its name on the cluster NDB names (20:35). A DB server with no VM is shown first, because that is what an admin wants to know.
- **The notice is accepted once by a person, for one text** (20:34: "Once someone accepts the disclaimer you don't have to keep it no ?"). What is kept is the hash of the text and the date. It is asked between the right password and the session, so nothing opens before it, and a wrong password says nothing of it.
- **A fault that only a real lab shows is found with a check that prints no name.** The two checks sent on 18 December (volume groups, lists) read only, and print numbers, the names of fields and the words of the API: the answer can be pasted.

## 26. Decisions of 2.5e

- **Two views, and each type is in one** (Jerem, 18 December 13:50: "I propose of have a management view and an application view. NDB is management view, oracle deployed by ndb is in application"; the four pictures validated at 21:52). The view is the one of the component type (the usual ones in `views.py`; those an admin moved in the setting `names.type`, `views`), so a component never has to be put somewhere by hand. A folder of the tree shows in the views of the types it holds.
- **What the readings add has where it came from** (`meta.src`: `ndb` and the id there, `app`, or `k8s`) with what IT Factory wrote (name, environment, team, clusters). At the next reading, a field that is still what IT Factory wrote follows its source; a field that a person changed stays. What a person deletes is not added again (the settings `adds:*`). A database gone from NDB is said and kept: only a person deletes a component.
- **The team comes from the project of the VMs in Prism Central, or there is none.** Two projects that disagree give no team. With no team, only admins see the component: a name of a database can say more than its owner wants.
- **How an NDB is built is found, and can be said** (19:57: "ha : 2 ha proxy (vip), 3 api nodes, 3 repository nodes (postgresql) and still one ndb vm agent per cluster"). The API of NDB does not list its own VMs. `ndbform.py` goes by the address (no VM has it for itself: high availability), the clusters registered in it, and the names of the VMs. What an admin says in **Change it** takes the place of it, part by part.
- **The start order of an NDB is the order of Nutanix to stop it, the other way round** (NDB 2.5 Administration Guide): repository, HAProxy, API nodes, then the agents. The sample had the API nodes before HAProxy: corrected, and said to Jerem.
- **A manager is not a dependency.** On the map, Prism Central, vCenter and NDB are in a frame of their own under a database or an application: it goes on when they stop. Only what stops it when it stops is in **Runs on**.
- **A state needs evidence.** `Running` only when the reading saw each part run; `Read at 21:40` when the source answered and says no more; grey with its date once the reading is older than a day. A wrong "Running" is worse than none.
- **A user opens a cluster where they have VMs**, and sees these VMs only: no name of another VM, no capacity, no host. It replaces the rule of 2.5d, where the cluster of nobody was closed for them: they could not see where their own VMs run.
- **Which clusters a Kubernetes management cluster deployed is read from Cluster API** (`clusters.cluster.x-k8s.io`, one more rule in the read-only ClusterRole); Nutanix Kubernetes Platform is known by its namespace `kommander-flux`. A cluster whose YAML is the one of before works as before, without its managed clusters.
- **NSX is read, not imported** (15:26: "Why not import ?"; 15:27: "I don't have nsx currently but plan to"). `nsx.py` is written from the published reference of the Policy API (NSX 4.2) and tried on a stand-in: GET only, a user with the role Auditor. It gives the same shape as the networking of Prism Central, so VPCs and overlay, Network and the checks of overlaps are the same code.
- **The versions of the engines** (Oracle, SQL Server, PostgreSQL, MySQL, MariaDB, MongoDB) are read from NDB as it gives them, and shown as people say them: Oracle 19c, 23ai, 26ai from 23.26.
- **The start order has eleven stages** from this version: the Kubernetes clusters have their own, after the databases and before the applications.
- **Several servers are tried on real ones** (19 December, night). Until 2.5d the scripts of Deployment and recovery ran in my workspace against stand-ins of Docker, SSH and Keepalived, and each of these stopped them on a real server: the image got `python -m itfactory` twice, so a failover was refused; a setting that is not in `.env` stopped `replica.sh` without a word; the server that holds the moving address reaches it through `lo`, which Keepalived refuses; the image was not built on a server that waits (profile `promoted`); the old primary did not get the certificate of the new one, and the new one could not open the old one (no host key, no account); the end of a change of primary stayed on the server that had stopped; Patroni's image did not build (the order of its imports). `checks/docker/` in the handover starts two or three servers with systemd and a Docker engine each, and presses the buttons of the page. `tests/test_2_5e_servers.py` and `tests/test_2_5e_scripts.py` keep each point.
- **Whichever server is the primary manages the others** (`me_open`, `sync_list` in `ha.sh`): the first server takes the servers' key like the others, with a sudo rule for one script, and every server has the host keys of all. The script of the others (`/usr/local/sbin/it-factory-ha`) goes with the code at each update.
- **Make it the primary gives the work back** when the other server does not take over: IT Factory starts again here when the database of the other one still follows, and stays stopped when nobody can tell.
- **A failure says where it stopped** (`STOPPED server, script, line`, in the reason the page shows): a command that fails under `set -e` often says nothing.
- **A lost server comes back with the newest code** (tried on a real one, with a stand-in of Objects). A backup file of an older version was refused ("Restore it with that version"), and a new server that had started once with the newer code could not take the older one any more. Now its tables are made as they were then, filled, and brought up to this version, in one transaction: all or nothing, by the same migrations as an update. `checks/2.5e/old_versions.py` compares both ways, table by table, for each version since 2.2. The file says which version made it, so one of a newer version is refused with its name.
- **A new server is known from one in use** (`dbmove.untouched`): the settings that the first start writes by itself (its certificate, the first texts of the sign-in page, what it says of its server) are not content. `rebuild.sh` asked to type `replace` on every new server since 2.3b: a question that is always asked is not read any more. The export password is asked by the script, hidden from its first letter: the terminal of the container showed what was typed before it was ready.

## 27. Decisions of 2.5f

- **Any second of the last 30 days, with a tool made for it** (the sample was seen on 16 December). pgBackRest keeps a full backup each week, the differences each night and each change (WAL) within a minute, in a bucket of Nutanix Objects that has nothing else. It is the same for one, two and three servers. Our own export to S3 stays: it is one file that any IT Factory opens, without pgBackRest.
- **The bucket says nothing to who has only the bucket.** pgBackRest encrypts it (AES-256) with a key made here, sealed in the vault, and in the break-glass file: the day the server is lost, that file opens it. The secrets inside are under the master key too, as in every copy.
- **The database still reaches nothing, except its bucket.** Its network has no way out, on purpose, and pgBackRest runs with it. On real containers it could not reach Objects (19 December). The easy way, a network with a way out, opens everything to it; so does every rule of a firewall that is forgotten after a restart. Instead, a relay (`bucketway.py`, a container of the same image with no key, no volume and no right) sits with the database on a second internal network, under an address that no LAN has (198.18.76.2), and the name of Objects leads there. It opens connections to the bucket's address and port only, and passes bytes that it cannot read: TLS goes from pgBackRest to Objects. `scripts/pitr.sh` writes it in `/etc/it-factory/compose-pitr.yml` when it is turned on, and takes it out when it is turned off. With three servers PostgreSQL is on the network of its server (Patroni, etcd), and needs no relay.
- **A backup is believed once it was read back.** Each week every file of the bucket is read and compared with its checksum. `pgbackrest verify` ends without an error even when it finds a damaged file (tried on 19 December with a file damaged on purpose), so its words are read, not its exit code, and the page names the backup.
- **A restored minute never goes over the database in use.** It is a second PostgreSQL in a container of its own, with no port and the same way out as the first one, read by the page for the comparison only. The switch saves the database in use in a file first, and it is the database that leaves that says who asked; the one that comes says at its first page that everyone is on it.
- **The drill stops the server for real.** A drill that closes things properly proves nothing: every container of the primary is killed at once (`docker kill`). What was lost is measured, not supposed: a mark in the database five times a second, written by a container of its own that counts only what PostgreSQL confirmed.
- **Two servers that both take changes is the one mistake that cannot be put right.** A failover by hand leaves the old primary with its database, and Nutanix starts its VM again by itself. So the work has a turn (`aside.py`): a number that goes up when IT Factory starts on a database that was promoted since. Each of the two servers asks the other one before its first schedule, then every ten seconds; the one with the lower turn steps aside: one page, `/health` that says no, nothing written. The answer is signed with the master key over a number chosen by the one that asks, so nobody else can send a server aside.
- **A server that stepped aside stays aside**, after a restart too, and when the other one does not answer: silence is not a reason to start on an older database. Only a person ends it: **Bring it back** (it becomes the replica), or `take-work` on its console when the other one is lost for good. That one is a command, not a button: the page that would show the button is the page of the server that must not act.
- **Three servers, and your own PostgreSQL, need none of it**: the servers share one database, and Patroni decides which PostgreSQL takes changes.
- **Bring it back keeps the older database in a file first** (`backups/aside-….dump`, apart from the daily copies and their cleaning): what it had accepted and never sent is there for who needs it.
- **Who holds the moving address is asked, not deduced.** The page calls `/health` on it and shows the server that answers. Until 2.5e it showed the primary.
- **A server that is removed leaves nothing behind.** Its replication slot goes from the primary (until 2.5e `psql -c` refused `:'slot'`, and `|| true` hid it: PostgreSQL then kept every change for a server that was gone), it loses the keys of the bucket and its nightly backup, and no check says any more that it is missing. `itfactory/pgcare.py` frees a slot left by an older version after ten looks in a row, one a minute: `replica.sh` makes the slot some seconds before the settings of a primary, and one look could fall between the two.
- **One minute also after a restart.** After a clean start, PostgreSQL 15 and later sleeps until its first checkpoint (five minutes) before it counts `archive_timeout`. `pgcare.py` asks it to read its settings again once after each start, which wakes it: the first changes go to the bucket within a minute, as the page promises.

## 28. Decisions of 2.5g

- **The screens in TypeScript 7 and React 19, the same pages** (Jerem, 18 December 21:40: "no 2.5 latest version typescript and react"). One shell draws the menu of every page, and React routes open them, in place of about 65 page templates and their compiler. Each page is a file of its own, loaded when it opens. `tsc` and typescript-eslint find nothing, with no rule turned off for the converted code; what is still typed `any` is counted, and that number may only go down (`tools/any.mjs`, `any-budget.json`).
- **Converted by tools, not by hand, then checked page by page.** The conversion of 2.5f was made by a chain that can run again from the start (`next/g` in the handover): the page templates turned into React, the types read from what the API really answers in the suite and the demo, the last remarks fixed by hand in a step of their own (`handfix.py`). Every page and every button of the demo was compared with 2.5f before the delivery.
- **What the browser loads first: 229 KB, against 3.4 MB.** The files carry a hash in their name, so the browser keeps them for a year and asks again only after an update; IT Factory compresses them once, in memory, and compresses the readings of the API above 1 KB. A change is never compressed.
- **Clean up asks the owners first** (Jerem, 19 December 10:04; the sample validated at 10:36). The owner of a thing nothing uses is, in this order: the one Prism Central names, when it is a login of a directory of IT Factory (a person's id is `login@directory`, so a person who never signed in can still be asked); who asked for it in IT Factory; the team of its cluster in Components. A bare local account of Prism, such as `admin`, is nobody. The question waits under IT demands; an answer never deletes. Only what can go is offered to delete; after 14 days with no answer, it goes with the reason of the change; Keep holds for 90 days. Migration 0028 (`cleanup_ask`) only adds.
- **A phone code that is right at another minute is still refused**, and the message and Activity say how far the phone is from the server (Jerem, 19 December 09:56: a code accepted only after several tries). Accepting it would widen the window an attacker has; saying it finds the clock that is wrong. `check.sh` checks that the clock of the server is set by a time server, within 5 seconds.
- **One stylesheet for every page now, so a class name is for one use.** Until 2.5f each page had its own CSS; in one application, the form class `group` (for a `fieldset`) also took the frame off the group boxes of the Dependency map. It is `fieldset.group` now. The comparison of every page with 2.5f found it, and nothing else of that kind.
- **Measured on the check server, over 20 Mbit/s with 20 ms of delay:** the first visit 0.75 s and 277 KB (2.5f: 2.3 s and 3.5 MB), each next page about 0.3 s, a second visit 17 KB (`checks/2.5g/speed.py`).

## 29. Decisions of 2.6a

- **Measured before it was changed.** `checks/2.6a` makes a lab of 5 Prism Centrals, 20 clusters, 10,000 VMs, 300 subnets and 300 accounts, and 200 people who click every 4 to 16 seconds. With 2.5g nobody had a page within a minute. The plan said "the VMs in a table of their own"; the measures said something else: the state of a page read every component twice for each subnet (5.7 s of 5.9), and FastAPI went through each answer again in the loop that all the requests share (33 ms of everybody's time for each page).
- **The VMs stay one setting for each cluster, held in memory** (`vmlists.py`), not a table of their own. A reading writes them all at once, every few hours, and most pages read them all: 10,000 rows take longer to read than one value. Each request asks PostgreSQL which lists changed (`xmin` and `ctid` of the row, without its value) and reads those. Nothing to migrate, and an older version can be put back. Beyond about 50,000 VMs, a table would be looked at again.
- **What many people ask and seldom changes is made once** (`memo.py`): the components and the subnets of the state, for all those who see the same ones. The key is what is hidden from the person, and a sum of the rows' `xmin` and `ctid`, so that any change, by any server, makes them again.
- **What is shared is never changed.** After each test of the suite, `tests/conftest.py` checks that no page changed a VM list or an answer it was given.
- **The pages that only compute go to processes of their own** (`pageproc.py`), and not the whole application to several workers: the tasks, the readings, a move to another database and the updates stay in one process, as they were written. A page process has the whole application and the same rights; it gets the question, and gives the answer. When one dies, the first process answers itself and starts them again after 30 seconds. None on a read-only server: its keys are in the memory of one process.
- **Several calls at a time, within one number for each Prism Central** (`pace.py`): the pages of a long list and the lists themselves share it. Busy (429 or 503): half as many, then one more after each twenty answers. Several sources are read at the same time, five at most; they write one after the other (a lock of PostgreSQL, so also between servers), because two Prism Centrals can bring the same subnet or the same address.
- **Not done in 2.6a:** answers smaller than the whole state (it now takes 40 ms, and 24 KB on the network), and a page of numbers on the speed of the pages (proposed, not answered).

## 30. Decisions of 2.6b

- **The role is asked, and what is not known is not guessed** (`maywrite.py`). A Prism Viewer may read who has which role (v4 `iam`: users, groups, authorization policies, roles), so IT Factory asks with the account itself. Only Nutanix's own viewer roles count as "it only reads"; a role made by hand is not judged by its name. A role can come from a group: the groups of the account are asked to the directory and compared by their whole DN. When one of these does not answer, the operation goes on, and Prism Central decides.
- **An admin has the last word.** IT Factory was written without seeing every Prism Central: **This account may write, whatever its role says** turns that stop off, for this account only.
- **A refusal is kept by kind.** A write answered 403 is kept with the part of the API that refused it, so that an account that makes subnets is not stopped for subnets because it may not delete a protection policy. Another account, **Test it**, or a write that passes ends it.
- **No trial write.** A delete of something that does not exist would show the right at once; it was not done: IT Factory writes nothing in Prism Central before its steps are shown.
- **What failed is planned again, not only sent again.** **Write it again** of Clean up goes through the checks of the day: what a VM uses since stays, what was deleted meanwhile ends the change, and an approval turned on since is asked.
- **A Prism Central is never read as a Prism Element** (Jerem, 20:43). Until 2.6a, a Prism Central that did not answer its own API at that moment, busy or being updated, was read through the older API of a Prism Element, which it also gives: the nodes of its clusters came in a second time, under it. Now that reading stops with the reason and changes nothing. The copies already made are removed on the page of the Prism Central, by an admin: an address that only a copy had goes to the node it copies.
- **The page of a component is in the area it was opened from** (20:42). It was a page of the user area alone: opened from Administration it changed the menu and the colours, and Edit went back. It now takes the menu, the colours and the way back of the page before; a user always gets the user area.

## 31. Decisions of 2.6c

- **What a Prism Central gives, it gives only where nothing was chosen** (`bypc.py`; Jerem, 20 December 21:46 and 21:48). Its environment goes to a cluster with none, and the cluster keeps the mark `envBy`, so that a change on the Prism Central follows at once; an environment an admin types takes the mark off and stays. Nodes and CVMs follow their cluster where they had none or the old one. Nothing is written in Prism Central.
- **The region is found, not copied.** The map already looked for the site of a cluster through its Prism Central; an NDB is now where the databases it deployed run, and a database is where it runs, else where its NDB is (`companymap.site_of`). Moving a Prism Central to another region moves all of it, with nothing to write again.
- **AOS on clusters and CVMs, not on nodes.** AOS runs in the CVMs and makes the cluster; a node runs the hypervisor. VM goes on every VM: on the VM components through `tags.py`, on the VMs of a reading in their chips, which are not components.
- **Every software of LCM, by its name in LCM** (21:55). A list of known names would miss what comes next (MSP, FSM, controllers...), so the name LCM gives is kept, with only the letters a version list takes. What LCM listed before and lists no more goes (`meta.vlcm` says what came from LCM); what an admin typed stays; when LCM does not answer, nothing goes.
- **First start adds what a lab has around its Prism Centrals** (21:49). NDB is read before anything is written, as a Prism Central is. Nutanix Central and Flow Security Central are added without being read: their API is to be seen on the lab first (Flow Security Central is part of NCM 2.x). The NKP clusters keep their own form, in Security: each needs a YAML applied on it first.
- **In Administration, the name opens the form** (21:55). An admin there comes to change something; the page of the component stays one press away (**Open**, and **Its page** on the form).

## 32. Decisions of 2.6d

- **A menu is a list of pages and of the calls they make** (`menus.py`). The server refuses the calls of a hidden menu where every request is checked (`core.signed_in`), so a page reached by its address gets nothing; the page itself says **Not shown to you**. Kept in one setting, `menus`, with no migration: a group with no line sees every menu, so nothing changes after the update.
- **The widest group wins, admins see everything.** Several groups add up, as rights do; the group of Admin has no line, so that nobody hides Administration from the admins.
- **Manages is the admin part of that menu only.** `core.admin` lets a call through when the person's group manages the menu of that call; the page of Administration that goes with it is opened to them, and nothing else of Administration. Where a menu has no part of its own (Backup and replication, Storage, My secrets), Manages is not offered. Managing Security is the Security right of 2.4a.
- **The red button is above every right** (`red.py`). The red team is named by a maintenance admin, not by the admins, and frozen while IT Factory is closed; the emergency account is closed too, as Jerem said ("nobody can use it unless the red ream"). One member closes; two open again, the second within 30 minutes. Why it was closed is sealed in the setting, for the red team only, and is not in Activity.
- **What keeps running when IT Factory is closed:** backups, copies between servers, syslog and the monitoring; what was sent to Prism Central or NDB goes on there. Tasks stop after their step, and `tasks.begin` and the scheduler start nothing. The read-only servers share the database, so they close at the same time.
- **The last way is on the console.** If no member can sign in, root on the server opens it (`scripts/red.sh open`), and syslog says it: whoever is root on the server can do more than that already.
- **A moving address belongs to the subnet of the server** (Jerem's lab, 21 December 2026). `ha.sh vip` checked that a route reaches the address; the default route reaches any address, so an address of another subnet was held on the card and reached from the server only. It now checks the subnet.
- **A component that answers as a Prism Central is one** (pc-blanchefleur, 21 December 2026). An update never changes a type, and the guard of 2.6b (`read(central=...)`) holds for components typed Prism Central only. Only a Prism Central lists itself in `domain-managers`: a component of a Nutanix cluster type that does gets the type Prism Central at its reading, with a line in the reading; its categories follow its type.
- **A list closes after a pick** (Jerem, 21 December 2026, 07:46: "the list still opens ... I think it affects all the lists"). In `combo()` (core/page.ts) and `CatMenu` (core/tags.tsx), the two that every page uses: a pick closes, except while the words typed still find others (2.2, "pc" with several Prism Centrals); **Done**, Esc and a click outside close too. One fix for every page, not one per page.
- **A DNS server is one with authority** (07:43: "VMs are categories as DNS"). An open port 53 is also a Kubernetes node or an Objects VM: a scan asks the SOA of each namespace of Administration, DNS, and only an answer with the AA bit counts (`envlines.serves`). What 2.5c gave wrongly is undone once, at a start where the servers of a namespace answer: never while the network is down.
- **One question for the settings of each request.** The red button and the menus are checked at every request: `core.preload` reads `red`, `redteam` and `menus` together, and one that is not saved is known missing until it is put.
- **A container is deleted only when it is seen empty** (08:21 to 08:23: Prism Central refused four containers of Objects, "referenced by a resource group", "contains VDisk(s)"; "can you check better if it used or not then ?"). An Objects store, NKP and NDB keep their disks in volume groups, not in VMs, so "no VM disk" was not enough: the reading now keeps the container of each disk of a volume group (`ctrs`), Clean up offers a container only when its size was read and is under 1 MiB, and never one whose name says what made it (`OWN_NAMES`) or that Prism calls internal. The delete step checks the same, so that a container typed in by hand is refused there too.

## 33. Decisions of 2.6e

- **Applications is a group of menus** (Jerem, 21 December 2026, 18:32 and 19:45). Each entry is a menu of 2.6d (`menus.MENUS`, with `group` and `start`): Databases and Business applications are seen after the update, Kubernetes, Object storage, Files and AI start hidden. One page (`AppList.tsx`) gives the six lists from `GET /api/apps/{kind}`; the readings of buckets, shares and models are 2.6f.
- **NDB writes only through `ndbmake.py`.** `ndb.py` reads, as before; `ndbmake.call` is the one place that writes, so the tests replace it with a stand-in NDB that answers as Jerem's NDB 2.12 did (`tests/test_2_6e_postgres.py`). Each request is the API Equivalent of his NDB forms (provision single and high availability, entity sharing, delete, extend storage), with NDB's own spelling (`quartelySchedule`).
- **The person's own login runs it** (10:11: "it will use his own name"). Typed at Create, used in memory by the task, never saved or logged: NDB records that person as the owner. For someone else, the NDB account of the component (a Super Admin, 10:07: there is no read-only account) makes it, then `POST /policy/access` shares it with them; a Super Admin user or group is refused by NDB and counts as done (it sees everything).
- **The passwords are saved before NDB has them.** A database password and a VM password made by IT Factory (a letter first, none of `^ ' ;`), and an Ed25519 key unless one of My secrets is chosen: in the vault (restricted, admins) and in the owner's My secrets, committed before the provision is sent. A database NDB did not make leaves its passwords there, said in the task.
- **Shared with an AD group, not a team** (23:04). Who manages Databases searches the whole directory (`directory.find_groups`); anyone else picks one of the groups of their own sign-in, and the server refuses another. NDB knows the group by its name (`DOMAIN\name`, `name@domain` and `CN=name` are the same); one NDB does not know is said on the row, the database stays made.
- **Backups outlive the database by its tag** (13:22, 13:24). The delete keeps the time machine (`deleteTimeMachine: false`) in Staging and Production; the job of each minute (`ndbmake.tick`, in the loop of `scanner.py`) tells in Activity and syslog from 3 days before, then the day before, and deletes the time machine at its date. `itfactory_database_backups_days_left` gives Grafana the same.
- **The engines are a table** (23:24: "prepare for other databases next"). `ENGINES` names the six engines of NDB with their `databaseType`; `BUILD` gives the request of each ready one. A new engine is its request from NDB's API Equivalent, its part of the form, and its tests; Administration only offers a ready engine.
- **The rules are one setting** (`dbrules`, over `DEFAULTS`): sharing by tag, days kept, longest keep, engines, sizes. Read at each check, so a change applies to the next operation; what was shared before stays as it was in NDB.
- **To confirm on NDB 2.12:** the address of the groups (`GROUPS`) and of the delete of a time machine (`TM_DELETE`), each one constant, and the VMs of a high availability database at its delete (its nodes, and its HAProxy VMs found by their names).

## 34. Decisions of 2.6f

- **No empty screen** (Jerem, 22 December 2026, 06:52 and 07:09). A page whose file cannot be read reloads the tab once a minute at most (the new names of an update), then draws **This page cannot be opened** with **Reload**; each page sits in an error boundary that draws it again once in 10 seconds, then says what broke; an error outside every page draws the app again, twice in 10 seconds (`createRoot` `onUncaughtError`). Password managers are kept off fields that are no sign-in (`data-lpignore`, `data-1p-ignore`): his video went dark when he clicked in the address field of Certificates.
- **A server called by its address keeps a checked certificate.** The setting `tlsnames` ({address: name}) is read with the published CAs before every call (`web.published_cas`), and `web.client` sends the name as SNI and checks the certificate for it (`sni_hostname`); the call still goes to the address. Only a name its certificate has, trusted now, is taken (`_names_ok`); a wildcard is checked as `it-factory.<domain>`. Set by an admin, in Activity; nothing is trusted without a press, because the password of the account goes to whatever answers.
- **First start fixes a certificate in the step**: it reads what the server sends (`/api/certificates/inspect`) and offers, one at a time, the CA with its fingerprint, then the name. It takes an account of the vault (no approval, one password for every environment) in place of typing one, and an address as the name of the component.

## 35. Decisions of 2.6g

- **Files in IT Factory, no registry beside it** (Jerem, 22 December 2026, 10:34 and 10:40). Pulp would have been one more server, one more database and one more set of rights for what is a list of files. `library.py` keeps the bytes in one folder (`ITFACTORY_LIBRARY`, `/library`), each under the id of its row, never under a name a person typed; the row says its SHA-256, its state and the server that holds it. The rights are those of the menus (Sees it, Manages) and, product by product, AD groups in the setting `library`.
- **Nothing is kept before it is checked.** An upload is written at its place in `<id>.part`; once whole, its SHA-256 is computed in a task and compared with the one typed. Right: the file gets its name and becomes read only. Wrong: its bytes go, a row says why for a week. A fetch is the same, with the SHA-256 its project publishes, read first; a project that publishes none is marked **as first seen**.
- **Only known sites, one redirect at a time** (`libfetch.SITES`). The address is shown before it is called; a redirect to another name is refused. Vendor files are never fetched: they ask for an account and an agreement.
- **A link is a token, kept as its SHA-256.** `/library/f/<token>` is the one address of IT Factory that needs no sign-in: one file, some hours, its first use in Activity. A VM, a Prism Central and a browser take a file the same way. The red button on that menu closes the links too.
- **Two people delete.** Retired first, used by no build, asked by one, approved by another. An upload that did not end is removed at once.
- **One script for every system, one source for three things** (`buildkit/postgresql.sh`, `buildsets.py`). The words between @ are filled for a set and a system, and the set pg18 has nothing of the high availability in it. The same file is what runs on the VM, what the page shows, and what the runbook is made of: `buildsets.runbook` takes the commands of each step from the script that ran and the answers from its log, so the runbook cannot say something else than what was done.
- **The steps run in the VM, not in the SSH session** (`buildvm.py`, `buildkit/ctl.sh`). `systemd-run` keeps them alive; IT Factory looks every 4 seconds and can lose the VM for 30 minutes. A server of IT Factory that stops gives the build to another through the lost tasks (`tasks.HANDLERS`).
- **The password is used once.** The host key is shown and accepted first; the check goes through the input of `bash`, with no file on the VM; then a key made for this build (`restrict`, sealed in its row) and a sudo rule for `ctl.sh` alone take over. The key, the rule and the folder go at the end, or with **Leave this VM**.
- **The disks shown are the disks formatted.** The page sends their names; the script takes them only if they are still empty (no partition, no file system, not mounted). It never guesses at that point.
- **Services off for NDB** (14:07: "services must be stops and not automaticaly started"). The last step stops and disables them, the VM restarts, and the final tests fail if one started or something listens on their ports.
- **NDB's lists warn, never block** (`buildsets.SAYS`, from the release notes of NDB 2.12). Rocky Linux 10 is not listed; Jerem asked for it all the same (13:35).
- **An update says what stops it** (his lab, 22 December, 15:57 to 16:04). The signed file reached the server without its end; the updater kept Git's last line (`index-pack died`) and the page showed neither that line nor that it was waiting. Now the browser gives the size it read (a cut file is refused), the updater keeps Git's own reasons (`words`), a file that cannot be unpacked is a check like the others, and the page says after 25 seconds that the updater did not answer, with the lines to run.
- **Later:** a new VM made in Prism Central, cloud-init, MySQL, MariaDB and MongoDB sets, a bucket of Nutanix Objects for the files, and in 2.8 the registration in NDB.

## 36. Decisions of 2.6h

- **An account is its user name and what it opens** (Jerem, 22 December 2026, 17:20). `account.use` stands beside `account.name`; the two together are unique (`uq_account_name_use`), and the user name alone no longer is. Names such as `admin-pc1` were the way round until 2.6g, and IT Factory then signed in with that made-up name.
- **One name to sign in, one to read.** `Account.name` goes to Prism Central, vCenter, NDB, NSX and AD; `Account.label` (`admin · Prism Central pc-1`) goes to pages, messages, the break-glass file and Activity. The pages have the same pair: `name`, and `accName()`; they pick an account by its id.
- **What it opens is words, not a link** (`accfor.py`). AWX is no component, so words are enough for everything; the words of a component (`accfor.words`) follow it when it is renamed (`accfor.follow`). The words are in clear, like the description: they name a system, not a person.
- **A user that each system has for itself is never shared** (`accfor.OWN`: admin, administrator, root, nutanix, administrator@vsphere.local). First start keeps one for each system even when the password is the same, because changing one does not change the other. A service account with the same password stays one account.
- **Nothing is filled in the accounts already there** by the update. `accfor.fill` does it when an admin saves the reading of a component with such an account, and only when no other component is read with it.

## 37. Decisions of 2.6i

- **Nothing opens because the mouse passes** (Jerem, 22 December 2026, 18:27, a video). What opens on hover changes the height of the page, the page slides, and something else is under the mouse. The families of `CatMenu` open on a click, or on the focus of the keyboard, and the menu never gets shorter while it is open (`show`, `tall`).

## 38. Decisions of 2.6j

- **A DevOps tool is a line of its own** (`devops_tool`, `devops.py`), not a component: GitHub has no server here, and AWX may be one container on a VM that is a component already. It may point to its component. What a kind of tool answers is one small function of `PROBES`; a new kind is a line of `TOOLS` and such a function.
- **It only reads.** GET, HTTPS, a trusted certificate, no redirect followed. Running a job of AWX is another decision, with its own rights and its own approval, and comes later.
- **A password never follows an address.** Who manages the menu is not always who sees an account. An account that this person does not see stays on the tool only while its kind and its address stay the same (`devops.fill`); otherwise a manager could send the password of an admin to a server of their own.
- **One lost call is not a fault.** The page shows it at once; Activity says it at the second reading. Two servers of IT Factory do not read twice (advisory lock 7061205).
- **No logo in the package.** A logo belongs to its owner. The browser resizes the picture (`core/appicon.tsx`), so the server needs no image library; the server takes a PNG of 128 by 128 at most, cleaned by `pictures.py` as every picture, and never an SVG. The address of an icon changes with it, so browsers keep it a year.
- **The versions are read, what NDB lists is written.** `libversions.py` reads the versions on the site of each project (the tags of its repository, its folder, PyPI) when a person chooses a product. What NDB lists comes from its compatibility pages, by system and for one VM or high availability, and is typed in `NDB`: to change with each version of NDB. A product NDB does not speak of says nothing, never "not supported".
- **What an account is for is a column, not a note** (Jerem, 22 December 2026, 19:23: "use for is not real good at the right of the screen"). In 2.6h it was small, under the name and in the panel on the right, and he did not find it. Lists of names are in alphabetical order.
- **An end is an end.** `relay.END` lacked one word the updater writes (`broken`): the task said Running for ever (Jerem's server, 22 December 2026, 18:48). A test now compares the words of the two programs. An updater that wrote nothing for 170 minutes was cut, and its task is said lost.
- **The updater is part of the version.** On a server updated by hand, IT Factory was at 2.6f and its updater from before 2.5e: it undid two good updates because of a DNS record. The updater now takes the one of the code before it does anything (`updater.fresh`); it trusts the same folder of root as before. Where a name points in the DNS no longer undoes an update.

## 39. Decisions of 2.6k

- **DNS through the directory, not through the DNS servers.** The zones of a Windows DNS kept in Active Directory are objects (`dnsZone`, `dnsNode`, and `dnsRecord`, whose bytes MS-DNSP describes). LDAPS is already there, with its CA and its accounts; dynamic updates would need Kerberos (GSS-TSIG) or open zones, and WinRM a way into the domain controllers. `addns.py` builds and reads the bytes; `adrecords.py` compares, plans, writes and follows. No new package.
- **A value is deleted by its exact bytes.** If somebody changed the record since it was read, the directory refuses, and what was written before in the same change is put back. No lock is needed, and Undo has the same protection.
- **The last record of a name leaves a tombstone,** as the DNS console does (`dNSTombstoned`, and a record of type 0): a name deleted as an object comes back at the next replication of another server. The same name made again takes this object.
- **Reading and writing are two accounts.** The account of the sign-ins never gets a right on the zones. **Test its rights** reads `allowedChildClassesEffective` and `allowedAttributesEffective`, which the directory computes for who asks: no test record is written.
- **Domain controllers, names that begin with `_`, `@` and the zones of other domains are never written.** A wrong record there stops the domain.
- **A change says where it stands on each DNS server.** Active Directory answers at once; its DNS servers read it every 3 minutes, other sites after their replication. The page asks each of them, and never says "done" for all.
- **What fills Network never replaces a person.** `compare` gives each address one state; only `new` and `name` can be ticked. By itself, only addresses never seen before come in: one that was released stays released.
- **The journal is for people, the History for IT Factory.** Two lists on one page, never mixed. The state carries what is open and the newest 40 lines of each project; the rest on demand. The texts are sealed as every content; Activity says that a line was added, not its text. `lint.secrets` refuses a password.
- **One frame for the engines after PostgreSQL** (`buildkit/frame.sh`): the disks, the settings, the run and the pack are cut from `postgresql.sh`, so they exist once, and the PostgreSQL scripts changed by one command only (`trap - ERR`, so that STOPPED is said once).
- **MongoDB is not compiled.** Its build fetches a toolchain and hundreds of packages from outside at build time: that is less controlled than the release file of its project with its SHA-256. It is said on the page and in the runbook.
- **SELinux stays as the VM has it.** NDB asks for it to be disabled before a MongoDB VM is registered. That is a choice for the person who gives the image to NDB (part 6 of the runbook), never a hidden step of a script.
- **The project is read from the VM.** Prism Central 7.6 may show no project named Default, and the project of a VM cannot be changed there (Jerem, 22 December 2026, 22:34 and 22:37): no name is looked for, the id is taken from the VM, and all zeros means none. The fields exist from prism v4.4, vmm v4.3 and microseg v4.3 (`ntnxapi.PROJECTS`, from Nutanix's packages 4.0 to 4.4): only the calls that need them use these versions. The security policies always do, where they exist: a policy read and written back in v4.0 would not carry its project.
- **Two categories can have the same key and value.** A category is chosen for a project (`prismprojects.usable`): its own first, then one shared with it. To take a category off a VM, every one with this key and value counts.

## 40. Decisions of 2.7a

- **An account is shown where the work is, its rights stay on the account** (Jerem, 23 December 2026, 08:13). `account_place` links an account to a component or to an environment; `accessto.py` gathers what one thing shows and asks `access.can_see` for each line. A link gives no right. The password still comes from `POST /api/accounts/{id}/reveal` alone, with its approval, its Activity line and its syslog line.
- **An application shows the accounts of its own servers,** not those of the DNS or the registry it uses. What it needs of the kind Server or VM is one of its servers; the rest is a service of others.
- **What a person may not see is not counted either.** A card with nothing for this person is not drawn; an application they may not see is "an application".
- **A team that copies, another that asks.** The approval of an account keeps the teams that do not ask (`approval.free`), so one account serves both. A script that sends an account without the new fields changes none of them.
- **NKP is read through its management cluster** (`nkp.py`). The NKPCluster is the truth since 2.18, the Cluster of Cluster API before; both hold the same topology, so one reader takes the first that is there. The versions of the two groups of NKP are tried in order: they are young, and will change.
- **Two sources for one node.** What the cluster itself says wins (ready, version, use); its machine gives the pool and what the node cannot say (it has not joined yet). A machine whose node left is not a node that is down.
- **Each minute, the smallest question.** `kubectl get nodes` is a table of a few short words for each node, where the list of the same nodes is hundreds of kilobytes: the table is asked. The reason of a node that stops is asked once, for that node alone.
- **The last minute is a setting** (`nkp_live:<source>`), written by one server at a time (advisory lock 7061206), and never opens a transaction while a cluster is asked. A cluster that does not answer keeps what it said last, with the hour of its silence.
- **"Available" means what its own management cluster runs.** NKP upgrades that one first. No site is asked for the newest version: nothing leaves the lab.
- **The menus are data** (`core/nav.ts`), written once and tested: each page once, by alphabet in its group. A group is a `details` of the browser with one name, so opening one closes the other without code. A group with one page left for this person is that page: a user with few rights has no useless folder.
- **On a phone the page comes first.** Until 2.6k the whole menu, a thousand pixels, came before it. Below 812 px, where the page goes under the menu, the menu is behind a button and closes at each change of page.

## 41. Decisions of 2.7b

- **zot, not Distribution.** An account that only reads could write with Distribution, which has no rights by folder. zot has them, serves over HTTPS, copies from Docker Hub on demand, and takes new accounts, new rights and a new certificate without a restart: tried on the real program. It is a service of its own, with no Docker socket, no capability, a read only root and the user 10001.
- **IT Factory writes the files of the registry** (`registry.py`), and the registry only reads them. The passwords are in the sealed settings; the files hold their hashes. `on` in that folder says that the add-on is on.
- **One account for one load.** `nkp push bundle` takes its password on its command line. The account `load-…` is made for that load and removed at its end.
- **Docker Hub is asked for listed folders only.** A name of a team that is missing here is never asked outside: somebody could have published it there (dependency confusion).
- **"Complete" means read again.** After a load each image is asked to the registry, from the list inside the bundle.
- **The library and the registry on one disk are counted together** before a load: 2 times the bundle to open it, 1.1 times for its images.
- **The options of `nkp` are read from its `--help`** (`nkpcli.options`). Its public pages are not always those of the version in hand: a missing option is named, and nothing runs.
- **Only the management cluster is written** (`nkpmake.py`), with a second ServiceAccount that cannot read a Secret and cannot delete. Each object is sent with `dryRun=All` first. A change of an object is a JSON Patch that begins with `test`: if somebody changed it since the page was read, it is refused.
- **A change is kept** (`kube_change`, K8S-0001): who asked, why, who approved, its steps, what NKP said. It is checked again at the last button and again when it is approved.
- **The first cluster uses the Docker of the server, so root has the last word.** The updater runs `scripts/nkp_first.py`, from a fixed list, with the options as data. The files come from a library that the application writes, so they run only when their SHA-256 is in `/etc/it-factory/nkp-allowed`, which only root writes; they are copied first, and the copy is compared.
- **Docker 29 keeps its images in the folder of containerd,** which may be on another disk than its own folder: the smaller one counts.
- **`task.done` and `task.total` are BigInteger.** They count bytes too.
- **A listed major version is enough** (Jerem, 23 December 2026, 20:12). NDB names exact versions; IT Factory says fine for each minor version of a major one it lists, and proposes the newest. The systems stay on the one that NDB names, since the build sets are made on it.
- **The library in views** (Jerem, 23 December 2026, 20:54). A family of `library.DISTROS` is in Distributions, any other in Applications: nothing else says where a product goes. An application added by the lab is a line of the settings of the library, with a key that begins with `app-`: no table, and the rights are the same as for the others.
- **The script of Oracle is a text** (`liboracle.py`). Its lines `download_file` are read, on edelivery.oracle.com alone; nothing of it runs. Its addresses hold the name, the e-mail and the IP address of the person, so the row of a file keeps the address without them. The access token goes to the first site only, never to the one it sends to, and lives in the memory of the thread that fetches.
- **A golden image gives its software to the user of the database** (`buildkit`): the last step does the `chown`, and `ok_owner` checks it, since NDB patches and copies the software as that user.
- **What Prism Central refused to delete is the truth** (Jerem, 23 December 2026, 21:56). No reading says which container a resource group holds, so a container refused with "referenced by" is taken from the list of Clean up for 30 days (`itopsclean._refused`, from the steps of the changes), and shown apart with the reason.
- **An update waits for what a restart would cut** (Jerem, 23 December 2026, 21:19). `tasks.WHOLE` names the kinds: those that write in another system, or carry a file. A test asks each new kind to be named there or excused. The wait is the task of the update itself (`args.held`), so it survives the page and is seen by every server; `relay.tick` gives it to the updater when `tasks.whole` is empty. While it waits, and until the restart, `tasks.begin` refuses these kinds, or the wait would never end; the last step of an upload is let through (`ends`). It gives up after 12 hours, so that a task that never ends does not stop the work of everybody.
- **Oracle Grid Infrastructure is a product** (21:21), with the rights of Oracle Database until it has its own (`library._as`): nobody loses or gains a file with the update.
- **An account with one password has it for every environment** (`automation._account`): the environment of a tool chooses a password only when the account has several.
- **A script or a YAML file in a project is read once for passwords** (`lint.secrets`), as the journal is: everybody who opens Projects reads the files.
- **The versions of HAProxy** come from the file of its official image on GitHub: the lists of www.haproxy.org leave HTTPS, and git.haproxy.org asks for a browser.

## 42. Decisions of 2.7c

- **One shape for three sources.** `livepc.py`, `livevc.py` and `hycu.py` ask, each in its own words, and give a `Seen`. `live.py` keeps it, and knows nothing of an API. A source that fails says so on its own line and stops nobody.
- **No session of the database is open while a source answers.** Each look reads what it needs first (`job_of`), asks, then writes in one transaction. The state of a source is a line of the settings (`live:<id>`), with a claim: with several servers, one of them looks.
- **Lists, never VM by VM.** 100 VMs in one answer of Prism Central, 50 in one question to vCenter, every 5 minutes. The state and the alerts come each minute.
- **A way of asking that is refused is not asked again.** Prism Centrals do not all take the same filter or the same order: `OPEN` and `NEWEST` are the ways, from the best to the plainest, and the one that worked is kept (`ways`).
- **The numbers are arrays of whole numbers**, one row an hour for each object, one a day after that: some thousand rows for each day of a large lab in place of millions. -1 is "the source did not say", and is never drawn as zero.
- **An alert is a key, not a message.** The same problem at the next look is the same row; what is not said any more is over; a limit is left 3 points under itself, so that it does not flicker.
- **A slow answer counts when it is asked for**: under 20 reads and writes a second, the time the disks take says nothing.
- **Reading only, and as the person.** The account is the one the component has already. A person sees the alerts, the events and the curves of the VMs that `vmlists` gives them; a datastore or a host is for the admins, who see the VMs it slows.
- **The numbers of an ESXi cluster come from its vCenter** (Jerem, 23 December 2026, 22:14). `cap.vc` keeps them apart, so that a reading of Prism Central does not cover them. Prism adds what vCenter does not know: how the Nutanix disks answer, their real room, the compression.
- **Room is counted once** (22:04). The containers of one Nutanix cluster share its disks, and a datastore of a storage array may be seen by two clusters: the totals of Storage count each disk once.
- **No syslog to receive.** "Who changed what" is asked each minute to the audits of Prism Central and to the events of vCenter: nothing to set in them, and nothing lost while IT Factory restarts, for a day.
- **HYCU is read, not driven.** Its field names differ from a version to another: each one is looked for under its known names, and what is not found is shown as not known. An API key first, since HYCU asks for one with two factors.
- **The three tables are temporary** (`tables.TEMPORARY`): not in the backup, gone after a restore, filled again by the next minute.

## 43. Decisions of 2.7d

- **The program `nkp` leaves the server of the vault** (Jerem, 24 December 2026, 08:41 and 09:00). It starts a small cluster in a container engine, so it is root where it runs. A **machine for nkp** is a Linux VM that holds nothing else. Until one is ready, the path of 2.7b stays (the updater, `nkp-allow.sh`): an update changes nothing by itself.
- **One program there, one rule of `sudo`.** `itfactory/nkpkit/box.py` is copied to the machine: Python 3.8, the standard library only. The user `itfactory-nkp` may run it as root and nothing else, and its key opens from the addresses of IT Factory only (`from=`, `restrict`). `box.py` takes words from a short list, never a command: `look`, `put`, `exec` (a `--help` or a `--dry-run` only), `start`, `status`, `out`, `stop`, `clean`, `leave`.
- **A job goes on without IT Factory.** `start` hands it to `systemd-run` (or a detached process), and answers at once; `status` gives its lines from a number; `out` gives its result once, then deletes it. A restart of IT Factory loses nothing: `nkpfirst.tick` and `nkpcli` follow the job from any server.
- **Passwords go on the input of `box.py`, over SSH.** The request is read, then removed; the lines of `nkp` are masked on the machine before they are kept. The password that sets a machine up is used once and never saved; the key that IT Factory makes for itself is sealed in the row of the machine (`nkp_machine.key`), never shown.
- **The SSH key of the machine is compared by a person, once.** After that, another key stops everything before a word is sent (`buildvm._Same`).
- **One job at a time for each machine**, with a claim that ends by itself (`lease`, 15 minutes, renewed while the job answers). Several machines work side by side; a machine can be kept for some Prism Centrals (`pcs`).
- **The form reads, with the account that reads** (`nkpform.py`). The node images: the category `NKPImage` first, whose value is the NKP version, then the name, which only says the Kubernetes. The addresses: outside every pool and DHCP range, free in Network, on no VM, and the gateway never; when Network does not know the gateway, the first and the last address are left. The check then asks the addresses themselves (a ping, three ports): Network can be wrong.
- **The usual choices are a setting** (`nkpusual`): for each cluster a subnet, a range kept for NKP, a container, a project. A range that crosses a pool is refused when it is saved.
- **A link of the Nutanix portal is a key** (09:33). `libnutanix.py` reads the file name, the version and the end of the link from the link itself, calls `download.nutanix.com` and nothing else, and gives the link to the thread that downloads. The row keeps the address without its query; no table and no log line has the signature (a test reads every table).
- **Several images, one check.** `libimages.add_many` checks every file, every Prism Central and every cluster before the first call, then makes one task for each image. Prism Central pulls the file from IT Factory; nothing is pushed. A name that is there already is left as it is.
- **The category is written with the image**, when the file is a disk image of the product NKP with an NKP version. On an image that is there already, `libimages.mark` reads it, adds one category and sends it back with its ETag (`prismwrite.change`): if someone changed it in between, Prism Central refuses and nothing is lost.
- **Not built, on purpose:** the upgrade of the management cluster and `nkp create image`, whose options are not known here; the other bundles as files of their own, until their names are known. An image that is only in the library is named by the form, not sent by it: sending is a step that a person sees.

## 44. Decisions of 2.7e

- **Files and Object storage are read, never written** (Jerem, 23 December 2026, 21:26). `nas.py` reads the v4 lists of Prism Central (files 4.0; objects 4.1 then 4.0) inside the reading of each Prism Central (`prism.inventory`, parts `files` and `objstores`), keeps them in the settings `pcfiles:<pc>` and `pcobjects:<pc>`, and a part that was refused keeps what was kept. The FSVMs are the VMs named `NTNX-<file server>-<n>` of the inventory: no other call. A person sees a share or a bucket through the menu lines **Nutanix Files** and **Object storage** (Manages for the settings).
- **The policy of a bucket comes from the object store itself, over S3** (24 December, 14:29), with an access key kept in the vault (`nas:keys`): `GET ?policy`, signed with SigV4 by `s3.py`, 8 at a time, 300 buckets at most. Prism Central does not give it. Only who reads and who writes is kept, not the document.
- **One library for several servers** is a folder, not a copy: `LIBRARY_SHARED=yes` says that every server mounts the same folder; a file belongs to the row that names it, and `library.here()` says whether this server sees it. Nothing is synchronised by IT Factory.
- **The inbox** (`libinbox.py`) is a folder of the library where `scp` puts files. A file is taken after 30 seconds without a change, by a move on the same disk, then compared with the SHA-256 the person pasted, as an upload. Nothing is read from a file before that and none is run. **My Oracle Support has no reader:** its new portal gives no download script and signs in with a second factor; its files come through the inbox.
- **PostgreSQL 17 is the script of 18 with other words** (`buildsets.PG`, `@PGM@`, `@PGV@`, ...): one script to maintain, and the scripts of 18 are byte for byte what they were before the step of NDB.
- **"Is it ready for NDB?" is a step that IT Factory can check, not a promise of NDB.** The step `ndb`, shared by every set, installs what `ndb_linux_prechecks.sh` looks for, and makes the user NDB signs in with (`NDB_USER`) with `sudo` without a password and **no password**: the script never sets one, so nobody can sign in with it until its owner gives it one. It does not change SELinux and installs no firewall: both are said, and left to the owner of the VM. Its checks are the last group of `validate`. A step that fails inside its own log now writes its last words on the screen too (`exec 3>&1`).
- **Reset an AD password is an IT demand** (`routes/adreset.py`, written for 2.2 and parked, brought to 2.7e). Three accounts never mix: the one that reads the directory, the one that resets (three rights on the allowed OUs, from the vault), the person. The demand keeps the DN, never a password; the checks and **the steps are read before the reset**; the password is made by `adpw.make_password` to the rules of the domain, sent to the PDC emulator first, and kept sealed in `demand.handout` until it is shown **one time** to the person who asked (then removed), or put in the vault account with this user name and no system (`use` empty, 2.6h).
- **The passwords of Prism are read before anything changes them** (`prismpw.py`; 24 December, 11:46). The list `system-user-passwords` of clustermgmt is asked under v4.4 down to v4.0, kept in `pcpasswords:<pc>`, and shown beside the vault account kept for each admin (`accfor.find`). The change of an admin password is not in 2.7e: it is a write that can lock a cluster out, on a call never tried; it comes by hand first, with the new password saved in the vault before Prism is asked.

## 45. Decisions of 2.7f

- **A message is never a wall.** `toast()` kept a text 70 ms a character with `pointer-events: none`: a long answer of a server covered the page for a minute. It now closes on a click, on its ×, on Esc and after 20 seconds at most (`core/state.ts`, `untoast`), and scrolls when it is long. The text is not cut: what a reading says is still said whole.
- **A statistics list of Prism Central is asked the way that Prism Central takes** (`livepc.SELECTS`): nothing, then `$select=*`, then each number by name (`stats/<name>`), as Nutanix's own client documents; a 400 moves to the next way, the way that worked is kept in `ways.select`, and the last refusal is said with the words of Prism Central (`livepc.said`, from `data.error` of the v4 answer).
- **A site of the map draws the lines that are asked for.** With four switches and five clusters every line crossed every box. `SiteLevel` (`world.tsx`) keeps the box pointed at (`hot`) or pinned by **Linked to** (`pin`) and draws only its lines; **Show every line** is one press away. A cluster shows its 3 fullest containers (sorted by how full), the others on a press. What manages the clusters is a grid of frames (`.wm-frames`), not a column.
- **Input and Output** are the two words for the sides of a flow, everywhere; Prism Central's own Inbound and Outbound are not shown any more (`security.kind_of`).

