# Strongbox

Service accounts, passwords, SSH keys, certificates, network addresses and a dependency map, with sign-in through Active Directory, LDAP or Authentik.

**To install, test, update or move it: [DEPLOYMENT.md](DEPLOYMENT.md).**

## Versions

| Version | What is new |
|---|---|
| 1.2.0 | Teams made of directory groups; accounts seen by some teams only; passwords that open only after someone agrees, for a limited time; projects on a timeline (vertical or horizontal), asked for by users and approved by admins, with owner, history, links and files; subnet scan by ping and port families. Also: no lock-up under heavy load (a queue at the door) |
| 1.1.0 | The dependency map: what each component needs, what stops if it fails, and in which order to start everything. Each component has its own page, with its FQDN and IP addresses. Everyone looks, admins change. People who manage their own subnet now choose its clusters and applications from the list: only admins add new ones |
| 1.0.1 | The guide: SELinux, and Docker on Rocky Linux 10. The sample, and the Visual Studio Code workspace |
| 1.0.0 | First version |

## What is where

| Folder | Content |
|---|---|
| `strongbox/` | The application: Python, FastAPI, PostgreSQL |
| `strongbox/routes/` | One file for each part: sign-in, vault, certificates, network, components, API forms, settings |
| `strongbox/migrations/versions/` | The changes of the database tables, applied in order when Strongbox starts |
| `strongbox/static/` | The finished interface, made from `frontend/`. It is kept here so that installing needs no Node |
| `frontend/` | The source of the interface: `pages/` for what people see, `src/app.js` for what it does |
| `tests/` | Automated tests |
| `samples/` | The sample application, to open in a browser, and an example of the export |
| `strongbox.code-workspace` | Opens the project in Visual Studio Code, with ready-made commands in Terminal, Run Task |
| `scripts/` | Commands for the server: setup, check, backup, restore |
| `helm/strongbox/` | Kubernetes |

## Security, in short

- Every password and private key is encrypted with AES-256-GCM before it reaches the database. The master key is never in the database.
- Each encrypted value is tied to its own record: one copied onto another record cannot be opened.
- User names (people and service accounts) are encrypted too, with AES-SIV: the same name always gives the same encrypted text, so Strongbox can still find "the addresses of this person" without the name in the database.
- Display names, Activity and project history, project links and files, API calls, certificates and certificate requests are encrypted with AES-256-GCM.
- Activity is searched through keyed fingerprints of each word, kept in an index; part of a word is found by reading and decrypting the newest 200,000 records.
- Host names, IP addresses, subnets and component names stay readable: they are network data, not people.
- Rights are checked by the server at every request. A restricted account does not exist for a user, even when searching.
- Every sign-in, every password shown or copied, and every change is recorded in Administration, Activity.
- API calls always use the person's own directory account. Its password is never stored.
- The container runs as an ordinary user, with no privilege and a read-only file system.

## Change something

**The application.** Run the tests, in containers:

```bash
sudo docker compose -f docker-compose.test.yml run --rm test
```

**The interface.** With Node 22, then push `strongbox/static` with the rest:

```bash
cd frontend
npm ci
npm run build
```

**Add a new part.** Create a file in `strongbox/routes/` with a `router`: it is loaded automatically. If it needs tables, add them in `strongbox/tables.py` and write the next file in `strongbox/migrations/versions/`. Every new address must be added on purpose to one of the lists in `tests/test_rights.py`, or the tests fail: this is how nothing is exposed by mistake.
