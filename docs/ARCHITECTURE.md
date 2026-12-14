# Adminbox architecture, in TOGAF views

Version 1.9b, 14 December 2026. This document describes Adminbox as it is, then where it goes. It follows the phases of the TOGAF Architecture Development Method: vision and principles, then the business, data, application and technology architectures, then the opportunities, the migration plan and the governance. The diagrams are in Mermaid, so GitLab and GitHub draw them; they follow the layers of ArchiMate (business, application, technology).

The **design register** holds the details that change often: requirements (R-xx), risks (K-xx) and architecture decisions (D-xx), each with its TOGAF domain. This document names them where they apply. Register: the Sheet "Adminbox design register" in Claude, kept up to date with each version.

## 1. Vision and principles (phase A)

**What Adminbox is for.** One place, in the lab and owned by the team, for what an infrastructure team needs every day and must never lose: the passwords and keys of service accounts, the inventory of what runs (clusters, nodes, switches, networks, versions), who depends on what, and the work around it (approvals, projects, cluster bookings, licences, IT demands).

**Who it is for (stakeholders).**

| Stakeholder | Concern |
|---|---|
| Infrastructure engineers (users) | Find a password or a way in fast; ask for what they need; know what runs where |
| Admins | Keep the inventory true; decide who sees what; answer requests; keep Adminbox itself running |
| Managers | Approve what needs approving, never their own requests; see critical projects |
| Security and audit | Every secret encrypted, every access recorded, nothing leaving the lab unless chosen |
| The owner of the lab (Jerem) | Updates he signs himself; a design he can explain; no outside service by default |

**Principles.** Each has its rationale and what it implies.

| Principle | Rationale | Implications |
|---|---|---|
| P1. Nothing leaves the lab by default | The vault opens the lab: it must not depend on, or talk to, the Internet | No call home, no outside fonts or scripts; syslog may go outside over TLS when an admin chooses (D: syslog); AI add-ons talk to a model in the lab unless an admin allows another |
| P2. Secrets are encrypted with a key outside the database | A stolen database or backup must give nothing secret | AES-256-GCM tied to each row, AES-SIV for names that must stay unique; the master key in `/etc/adminbox/master.key`, never in a backup |
| P3. Every action is recorded | Audit, and trust between admins | Activity for every change, reveal, approval and reading; Activity itself encrypted |
| P4. Separation of duties | A person never approves their own request | Bookings, access to passwords, project dates and IT demands: another person answers |
| P5. Least privilege | People see only what they need | Rights Admin, User, Manager from directory groups; restricted accounts and components; teams |
| P6. Only signed code runs | Nobody can put code on the server through Adminbox | Updates are Git bundles signed with a key that never leaves the PC; checked before anything changes |
| P7. Data between versions is only added | Any backup restores into a newer version | Migrations add tables and columns, never rename or drop; a test per version upgrades a full database of the previous one |
| P8. Plain words | People act on what they read | Pages, messages, comments and this document say what happens, in plain English |
| P9. Read before write with outside systems | Adminbox must not break what it describes | Prism, scans and imports only read; actions on other systems come only from forms a person sends: API forms, and the automation of IT demands once a demand is approved (1.9b) |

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
  participant A as Adminbox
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

**Lifecycle.** Nightly backups (`scripts/backup.sh`) keep everything encrypted; restoring needs the master key. Activity is kept; sessions are not backed up.

## 4. Application architecture (phase C, applications)

```mermaid
flowchart TB
  B[Browser: pages compiled from frontend/pages, app.js] -->|HTTPS, JSON| W[Web application: FastAPI, adminbox/routes]
  W --> ST[state.py: what one person may see]
  W --> CR[crypto.py: master key, AES-GCM, AES-SIV]
  W --> DB[(PostgreSQL 18)]
  S[Scheduler thread: automatic scans each slot] --> SC[scanner.py]
  S --> PZ[prism.py: versions from Prism]
  W --> DIR[directory.py: AD, LDAP, FreeIPA] 
  W --> SSO[sso.py: SAML, OpenID Connect, Authentik]
  W --> API[apiforms.py: API forms, person's own account]
  PZ -->|GET only, Viewer account| PRISM[Prism Central v4 / Prism Element v2.0]
  W --> AU[automation.py: IT demand steps, in a thread]
  AU -->|vault account without approval, HTTPS, published CAs| EXT2[Prism Central, AWX, webhooks]
  W --> SY[syslog.py: RFC 5424 over TLS]
  W --> M[/metrics for Prometheus/]
  U[Updater service on the host] -->|signed bundle, git, docker compose| W
```

**Interfaces.** One REST API under `/api`, used only by the pages (a header proves the call comes from them); every route says who may call it in its docstring and is listed in `tests/test_rights.py`. Sign-in through the directory, or SAML and OpenID Connect. Outgoing: the directory, Prism (read), API forms (a person's own call), syslog, Prometheus reads `/metrics`. Every outgoing HTTPS call trusts only the certificate authorities published in Certificates, never the system's list; an admin reads what a server sends (`POST /api/certificates/inspect`, reading trusts nothing) and publishes one of its CAs after comparing its SHA-256 fingerprint (`POST /api/certificates/trust`, a server's own certificate is refused).

**Rules held by the server, not by the pages:** rights per route; who sees what (`state.py`); separation of duties; every answer of an IT demand checked against the published form; addresses refused when only the server itself could reach them.

## 5. Technology architecture (phase D)

| Layer | Choice |
|---|---|
| Host | Rocky Linux 10 VM on Nutanix AHV; SELinux enforcing; firewalld |
| Runtime | Docker Compose: `app` (Python 3.13), `db` (PostgreSQL 18) on an internal network the host itself cannot reach; optional Prometheus and Grafana |
| Alternative | Kubernetes with the Helm chart (NetworkPolicy for the database, ServiceMonitor) |
| TLS | Your certificate, or a self-signed one Adminbox makes for its address |
| Code | GitLab `jerem/adminbox` and GitHub `jerem-nuta/adminbox`; CI: lint (ruff, ESLint, Prettier), tests on PostgreSQL 18, image, Trivy and SBOM |
| Updates | Signed `release-X` tags in Git bundles; the updater checks, backs up, builds, starts, checks, and goes back by itself on failure |

## 6. Opportunities, solutions and migration (phases E and F)

| When | What | Register |
|---|---|---|
| After 1.9 | **AI add-ons**, designed below; built in the next version | ROADMAP |
| 2.0 | **Replication to another Docker server**, designed below | ROADMAP |
| Each version | Docstrings for the remaining core modules (listed in `ruff.toml`); the UML document and the guides | ROADMAP |

### AI add-ons (designed in 1.9, built later)

```mermaid
flowchart LR
  P[Person] --> AD[Add-on: IT demands helper, form designer helper, automation mapping, Ask the lab]
  AD -->|only the data its scope allows; never secrets| GW[AI gateway in Adminbox: redaction, limits, Activity]
  GW -->|OpenAI-compatible API| LLM[Model in the lab: Ollama, vLLM, Nutanix Enterprise AI]
  GW -.->|only if an admin allows it| EXT[Outside provider]
  AD -->|a proposal| P
  P -->|checks and confirms| A[Adminbox acts]
```

- **Off by default.** Administration, AI: the model's address, the model, an API key kept in the vault, the add-ons turned on, a daily limit per person.
- **Each add-on declares its scope**: the Adminbox data it may read (such as published forms, components, subnets). The gateway builds the context from that scope only; passwords, keys, serials and encrypted texts are never sent; a filter removes anything that looks like a secret.
- **The AI proposes, a person confirms.** No add-on changes anything by itself.
- **Recorded:** every call in Activity (who, add-on, size), never the full prompt.
- **First add-ons:** IT demands helper (describe the need in words: the form is chosen and filled, the person checks and sends); form designer helper (describe a form: fields, lists and rules are drafted); automation mapping (read a Swagger file, map the form's fields to the inputs); Ask the lab (questions on components, networks, versions and dependencies, answered from what the person may see).

### Replication to another Docker server (planned for 2.0)

1. **Standby copy:** a timer on server A copies each backup to server B over SSH; B checks it and restores it, its app stopped. Failover: start B's app, move the DNS name or a VIP.
2. **Two app servers, one external HA PostgreSQL** (such as the NDB PostgreSQL 18 image with Patroni, etcd, HAProxy and Keepalived), one app active. To change first: the updater (one server), the syslog queue, a test of the scheduler lock with two copies.
3. **Streaming replication of the built-in database** over a dedicated network with TLS.

In every option: the same master key and the same version on both servers, and a failover tested once.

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
| The address of Adminbox lives in the database | Changed from the page; `ADMINBOX_HOST` is only the first name |
| ruff, ESLint and Prettier gate CI; Prettier formats `app.js` | Readable code, the same style everywhere, mistakes found before tests |

## 9. Decisions of 1.9a and 1.9b

| Decision | Why |
|---|---|
| Admins read a server's certificates and publish one of its CAs after comparing the fingerprint; a server's own certificate is refused | Trust stays explicit and checked against the PKI, never "accept this certificate" |
| The automation of a demand is copied into the demand when it is sent (`demand.auto`) | The manager approves what will run; a later change of the form does not change it |
| The address of each step is fixed by the admin; answers only fill the path (URL-encoded), headers and JSON body | A person cannot send Adminbox to another host through a demand (no SSRF through answers) |
| Steps sign in with a vault account that opens without approval, never a password typed in the form; secrets in Swagger inputs come only from the vault | Secrets stay in the vault; Adminbox can run by itself, and Activity names the account |
| Each form chooses: the team presses Run, or it runs by itself after approval; optionally marks the demand done | Some actions need a person's eye, others are routine |
| Calls run in a thread; a run is marked started in the request, so two never overlap; a run older than 15 minutes without an end is shown as stopped | Long calls (an AWX job) never hold a page or a database lock |
| What was sent and answered is kept with the demand, encrypted, for the team and admins; the person who asked sees results only | Troubleshooting without exposing internal answers to everyone |
