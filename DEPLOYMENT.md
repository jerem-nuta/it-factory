# IT Factory: deployment, testing and migrations

Version 2.7f, for Rocky Linux 10, Docker and PostgreSQL 18, with the code on GitHub (`jerem-nuta/it-factory`, private) or your local GitLab. IT Factory 2.7f is installed new, on an empty server, as below, or as a signed update of any version since 2.2 ([Each new version](#each-new-version)); no new Python package since 2.4a; migrations 0028 to 0036 only add, and 0034 makes two counters bigger; 2.7e and 2.7f have no migration. New in 2.7f, the fixes of the evening of 2.7e: **a message closes** on a click, on its ×, on Esc, and after 20 seconds at most; **the numbers of the VMs in live monitoring** are asked by name when Prism Central refuses the list (400), and a refusal now ends with the words of Prism Central; **the Dependency map, a site** shows the lines of one box at a time, the 3 fullest containers of each cluster, and the Prism Centrals side by side; **Input** and **Output** are the words for flows. New in 2.7e: **Files and Object storage, read from Prism Central** ([step 74](#step-74-files-and-object-storage-27e)): the shares with their rights, the buckets with their policy, nothing written; **one library for several servers** ([step 75](#step-75-one-library-for-several-servers-27e)) and **a file brought with scp** ([step 76](#step-76-a-file-brought-with-scp-27e)), which is also how the files of My Oracle Support come; **PostgreSQL 17 from source, and "Is it ready for NDB?"** at the end of every build ([step 58](#step-58-build-a-golden-image-for-ndb-26g)); **Reset an AD password by IT demand** ([step 77](#step-77-reset-an-ad-password-by-it-demand-27e)), off until you turn it on; **the passwords of Prism, reading only** ([step 78](#step-78-the-passwords-of-prism-reading-only-27e)): the change of the admin passwords is not built. **Nothing to do after the update.** From 2.7c or older, `it-factory-2.7f.update` brings the versions between together; from a version before 2.7b, once: `sudo bash scripts/install-updater.sh`; and read step 66 before you turn the registry on: it needs room on `/data`. What came with each version is in README.md, and below for the steps after an update from an older version.

<details>
<summary>What each version from 2.2 to 2.7b brought, and what to do after it</summary>

New in 2.7b: **a container registry inside IT Factory** ([step 66](#step-66-the-container-registry-27b)), off until you turn it on, with the images of NKP, those of your teams and copies from Docker Hub; **IT Factory writes in NKP** ([step 67](#step-67-change-nkp-new-cluster-pools-nodes-upgrade-27b)): new cluster, pools, nodes, upgrade, each step shown before, with an approval if you want one; **the first cluster of NKP, made from this server** ([step 68](#step-68-the-first-cluster-of-nkp-made-from-this-server-27b)). The Software library has views (**Distributions**, **Applications**), your own applications and **Fetch from Oracle** ([step 57](#step-57-the-software-library-26g)), and fetches files of more than 2.1 GB, the disk images of Oracle Linux and the programs of MongoDB. **An update waits for the end of what runs** ([Install updates from the browser](#install-updates-from-the-browser)). **Once, after the update:** `sudo bash scripts/install-updater.sh`.

New in 2.7a: **the accounts where the work is** ([step 63](#step-63-access-the-accounts-of-a-server-an-application-an-environment-27a)): user name and password on a server, an application, a VM and a whole environment, for the people who may use them, and **RBAC settings** in place of who can see and who can use. **The clusters of NKP** ([step 64](#step-64-the-clusters-of-nkp-27a)): versions, node pools, nodes, upgrades, the state of the nodes every minute; **after the update, apply the new YAML once** on each Kubernetes cluster that Security reads (step 64, 2). **The menu in groups** ([step 65](#step-65-the-menu-in-groups-27a)): 7 lines in place of 26.

New in 2.6k: **the DNS records of Active Directory** ([step 61](#step-61-the-dns-records-of-active-directory-26k)): host names and addresses listed, compared with Network, changed and removed with their steps shown first, their reverse record, and Undo; and **Network filled from Active Directory**. **The journal of a project** ([step 62](#step-62-the-journal-of-a-project-26k)): what was done, the tickets open and with whom, what works, what comes tomorrow, and **My day** to copy as text. **Golden images of MySQL, MariaDB and MongoDB** ([step 58](#step-58-build-a-golden-image-for-ndb-26g)). **The projects of Prism Central 7.6** ([step 50](#step-50-it-operations-25a)): a security policy and its categories are made in the project of its VMs. 

New in 2.6j: **DevOps tools** ([step 60](#step-60-devops-tools-and-the-icons-26j)), a menu of Applications hidden until an admin gives it: AWX, Ascender, GitLab, Gitea, Jenkins, SonarQube, Harbor, Nexus, Argo CD, Grafana, Prometheus, Vault, Authentik or any page over HTTPS, each with whether it answers, its version, its certificate, who opens it and how, and for AWX its job templates and last jobs; IT Factory only reads them. **Your own icons** for the tools, the databases and the products, from a PNG or a JPEG of any size. **Fetch from a project site** proposes the major versions, the ones NDB 2.12 lists first, then the minor versions that exist ([step 57](#step-57-the-software-library-26g)); a version that its project moved to its archive, such as Rocky Linux 9.7, is found there. An install that ended badly no longer stays **Running**, the page Updates says why it failed, a DNS record never undoes an update, and **the updater takes the one of the new version by itself after a git pull**. In the vault, what an account opens has its own column, **For**, which sorts the list ([step 59](#step-59-several-accounts-with-the-same-user-name-26h)); the menu Applications, the tools and the products are in alphabetical order. Migration 0031, no new package.

New in 2.6i: the menu of categories no longer moves under the mouse: a family opens on a click, and the menu keeps its height while it is open.

New in 2.6h: **several accounts with the same user name** ([step 59](#step-59-several-accounts-with-the-same-user-name-26h)): `admin` for AWX, `admin` for each Prism Central, each with its own password; the field **For** says which one, and every list, approval and line of Activity shows it. Migration 0030, no new package.

New in 2.6g: **the Software library** ([step 57](#step-57-the-software-library-26g)), a menu of Applications hidden until an admin gives it: vendor files (Oracle, SQL Server, Windows Server, VirtIO) uploaded from your PC in parts that go on after a cut, sources fetched from the sites of their projects through your proxy, ISOs and disk images sent to Prism Central or copied from it, each file kept only once its SHA-256 is right, given to AD groups product by product, downloaded through links that end; **build sets** ([step 58](#step-58-build-a-golden-image-for-ndb-26g)): PostgreSQL 18, alone or with high availability, built from source over SSH on a VM of yours (Rocky Linux 9.7 or 10, Ubuntu 24.04), its disks set up, tested, restarted and tested again, with a runbook and a script kept with each build. **After the update, give the library a disk of its own** (step 57). Migration 0029, no new package.

New in 2.6f (his lab, 22 December): a page whose file cannot be read (a tab opened before an update) reads the new version once, then says **This page cannot be opened** with **Reload**, and a page that breaks is drawn again, never a dark empty screen; a server called by its address whose certificate names its server only (a wildcard too, such as `*.nutanix.local`) is checked for that name, set in **Certificates** (**Use this name**) or in **First start**, where a certificate that stops a step is fixed in the step with one press, its fingerprint shown ([step 56](#step-56-a-server-called-by-its-address-26f)); **First start** takes an account of the vault, and an address as the name. No migration, no new package.

New in 2.6e: **Applications**, a group of the user menu (Databases, Kubernetes, Object storage, Files, AI, Business applications), each a menu of [Menus and groups](#step-53-menus-and-groups-26d), the new ones hidden until an admin shows them; **PostgreSQL made by NDB 2.12** ([step 55](#step-55-databases-from-ndb-26e)), single VM or high availability, from **Applications, Databases, New database**: IT Factory makes the passwords and saves them first (My secrets of the owner, the vault for admins), runs it with the person's own NDB login (typed, never kept) or, for someone else, with the NDB account of the component, tags it **Owner** and **Environment**, and shares it with its owner and an Active Directory group; **Add storage**, **Delete** with its backups kept 7 days in Staging and Production (told 3 days before, **Keep longer**, **Delete now**); **Administration, Applications, Databases** for the sharing levels, the days the backups stay, the engines and the sizes; **Copy user name** in the vault and in My secrets. No migration, no new package.

New in 2.6d: **the menus by group** ([step 53](#step-53-menus-and-groups-26d)): each directory group sees the menus an admin gives it (Hidden, Sees it, Manages), the server refuses the calls of a hidden menu, and a group that manages Network, Cluster booking, the Dependency map or My clouds gets that part of Administration; **the red button** ([step 54](#step-54-the-red-button-26d)): the red team closes all of IT Factory, or one menu, for everybody else, and two of its members open it again; `ha.sh vip` refuses a moving address outside the subnet of the server; a component typed as a cluster that answers as a Prism Central becomes one at its next reading; a list closes after a pick, with **Done**, Esc or a click outside; a scan gives the category DNS only to an address with authority for one of your DNS namespaces ([step 36](#step-36-dns-namespaces-optional-23a)), and at its first start 2.6d takes off what scans gave wrongly (Activity says each line); a vCenter reading shows its steps. Nothing to do after the update: every group keeps every menu until an admin changes it.

New in 2.6c: **what a Prism Central gives by itself**: its environment to its clusters that have none, with their nodes and CVMs, and its region to what it manages, to an NDB whose databases run there and to what an NDB deployed; **the categories Prism Central, AOS and VM** given by themselves ([step 14](#step-14-categories-optional)); **every software that LCM lists**, such as MSP, FSM or Flow Network Security, as a version of the Prism Central and of each cluster ([step 24](#step-24-versions-from-prism-optional)); **First start** adds NDB, Nutanix Central, Flow Security Central and the NKP clusters ([step 37](#step-37-first-start-23b)); in **Administration, Components**, the name of a component opens its form. Nothing to do after the update: the next reading of each Prism Central gives it all.

New in 2.6b: **IT operations stops an account that only reads** before the last button, and a delete that Prism Central refused says **Failed**, with **Write it again** ([50.1](#step-50-it-operations-25a)). The page of a component stays in the area it was opened from: from **Administration, Components** it keeps the menu of Administration, and **Edit** comes back to it. A Prism Central is never read as a cluster any more; one that has copies of the nodes of its clusters (read so before 2.6b, while it did not answer) shows them on its page, with **Remove these copies**. Nothing to do after the update, but that press where it shows.

New in 2.6a: **ready for 10,000 VMs and 200 people at once** (95 % of the pages in 0.2 s, where 2.5g gave none within a minute): pages made by several processes, **Network, VMs, All clusters**, and **Calls at a time** for each Prism Central. No change of the database.

New in 2.5g: **the screens in TypeScript and React**, the same pages, with the first file the browser loads at 229 KB (3.4 MB in 2.5f), each page loaded when it opens, and the files compressed and kept by the browser; **Clean up by owner**: each owner says Delete it or Keep it, under IT demands, before anything is offered to delete; a phone code that is right at another minute says how far the clocks are, and `check.sh` checks the clock of the server.

New in 2.5f: **[Restore to any minute](#step-52-restore-to-any-minute-optional-25f)**: any second of the last 30 days, from a bucket of Nutanix Objects (off until you turn it on); **[the failover drill](#69-the-failover-drill-25f)**, with two or three servers; with two servers, **a lost primary that comes back steps aside**, and **Bring it back** makes it follow ([6.3](#63-add-one-server-way-2)). Corrected: **Remove** of the second server takes its place out of the database too (until 2.5e that place stayed, and PostgreSQL kept every change for it until the disk was full); where it stayed, IT Factory frees it ten minutes after the update, and Activity says how much was kept. Nothing to do after the update.

New in 2.5e: **the Management view and the Application view**, in Components and on the Dependency map ([step 51](#step-51-the-management-view-and-the-application-view-25e)). The databases of NDB, the applications of your VMs and the Kubernetes clusters come in Components by themselves; the page of an NDB shows how it is built, and what it deployed; **an NSX Manager is read** as a vCenter is (51.6). **After the update:** read each NDB and each Prism Central once, and apply the YAML of Security again on each Kubernetes cluster (51.7).

New in 2.5d, from the tests of 2.5c: **every object of every list**, and the page of each Prism Central says what its last reading gave ([step 24](#step-24-versions-from-prism-optional)): **read every Prism Central and vCenter once after the update**; **which VMs use each volume group**, **Clean up**, the **Delete** of Subnets and VLANs, and **port groups in vCenter** written by **New subnet**, with an account of their own ([step 50](#step-50-it-operations-25a), 50.6 and 50.7); Storage by Prism Central, the VMs of a cluster and the network of a VM on the map, every name of NDB ([step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c)); the system of each VM as tags ([step 14](#step-14-categories-optional)); the notice of the sign-in page **accepted once by each person** ([step 19](#step-19-the-sign-in-page-optional)). There is no 2.5b: what was written for it is in 2.5c.

New in 2.5c, from the first day on 2.5a: **a cluster that a reading finds always comes in**, also when one of its addresses is inside an IPAM pool, and one button turns **Add what the readings find** on for the Prism Centrals and vCenters set before 2.5a ([step 24](#step-24-versions-from-prism-optional)); **the categories Nutanix, AHV, ESXi, Hyper-V and VMware given by themselves** ([step 14](#step-14-categories-optional)); **DNS servers and domain controllers in Environments by themselves**, at Save and after a scan ([step 36](#step-36-dns-namespaces-optional-23a)); **the certificate authority of a vCenter** read on the vCenter and trusted on one press ([step 26](#step-26-trust-the-ca-of-a-server-optional)); **Alien world** on the map, for what has no place yet ([step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c)); **one box for each value, with a +**, wherever several values were typed together; the **maintenance group found while you type** it ([step 35](#step-35-maintenance-admins-23a)); a **welcome text and a notice** on a new install ([step 19](#step-19-the-sign-in-page-optional)); **Disaster recovery with the same approval option as IT operations** ([step 50](#step-50-it-operations-25a), 50.2); and `scripts/clean.sh`, which takes IT Factory off a server to install it again ([Delete](#delete)).

New in 2.5a: [IT operations](#step-50-it-operations-25a) (Administration): rename, create and delete in your Prism Centrals, each step shown before it is written, with an approval by another admin as an option for each environment; what people may ask for in IT demands (a security policy, a storage container, copies of their VMs). **A Prism Central or a vCenter you add brings all it has**: its clusters, nodes, CVMs or ESXi hosts with their versions and their VMs, switches, subnets and VPCs, then what is new at each reading ([step 24](#step-24-versions-from-prism-optional), [step 37](#step-37-first-start-23b), [step 43](#step-43-read-a-vcenter-24a)). The **menu of Administration is in groups** ([below](#names-used-in-this-guide)). From a day of use on 2.4f: **only machines go in a rack** ([step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c)), the **details of a missed copy** (same step), **Components** on one line for each cluster ([step 11](#step-11-draw-the-dependency-map-optional)), and a **start order** in the order you start a room: power, network, nodes, CVMs, clusters, then the VMs ([step 34](#step-34-the-dependency-map-in-three-views)). **One signed file for every server since 2.2**, and `scripts/sign-update.sh` takes the `.update` file itself ([Each new version](#each-new-version)). Migration 0027 only adds.

New in 2.4f, the fixes of the first install on a real server (`jmoitfact-01`, 18 December): **the moving address** comes up on a new server again (from 2.3a, `setup.sh` wrote a VRRP password that Keepalived refused); **Test connection** of a directory and its line in the list answer again (they ended in an error 500 from 2.2); **a directory trusts a published sub CA**, as every other call does and as **Certificates** says (until 2.4e it also wanted the root CA); a **Back to First start** bar on the page a step of [First start](#step-37-first-start-23b) opens; **Look at its certificates** on a directory's certificate error; and the code on GitHub ([step 2](#step-2-put-the-code-on-gitlab-or-github)).

New in 2.4e: **each version comes as two files**: `it-factory-2.4e.update`, the update ([Install a new version](#install-a-new-version)), and `it-factory-2.4e-full.bundle`, the full package for a new install ([step 2.2](#step-2-put-the-code-on-gitlab-or-github)). And **the image builds again.** Its `pip install` takes ready-made wheels only, and `pyvmomi==8.0.3.0.1` (2.4a) is published as a source package alone, so the build of 2.4a to 2.4d stopped on it; the Dockerfile now builds it from its source (`--no-binary=pyvmomi`), with `setuptools` and `wheel` taken from the same index. **Your PyPI mirror must hold every package of `requirements.txt` at its exact version, and `setuptools` and `wheel`**: since 2.2 came `PyYAML==6.0.5` and `shellcheck-py==0.12.0.1` (2.3c), `pyvmomi==8.0.3.0.1` and `six==1.17.0` (2.4a).

New in 2.4d: [Kubernetes inside the Dependency map](#step-49-kubernetes-inside-the-dependency-map-24d): a cluster's nodes, where each runs and is plugged, CPU and memory, storage and network, for admins and the Security right; its namespaces and the lines between them, then one namespace with its pods, for the team that owns it. Apply the YAML of [step 46](#step-46-kubernetes-in-security-24c) again on each cluster added in 2.4c.

New in 2.4c: [Kubernetes in Security](#step-46-kubernetes-in-security-24c) (Add a Kubernetes cluster, read with its own read-only account; the Map around a namespace, a workload or a label), [Clouds](#step-47-clouds-24c) (Administration, Clouds, and My clouds for everyone) and [kubeconfigs in My secrets](#step-48-kubeconfigs-in-my-secrets-24c). Migration 0026 only adds.

New in 2.4b: [the vault's own key and the key shares](#step-44-the-vault-key-and-the-key-shares-24b) (Maintenance, Keys) and [the read-only server](#step-45-a-read-only-server-24b) (Deployment and recovery, Add a read-only server; it starts locked and opens from the primary, or with two key shares). Migration 0025 only adds. From 2.4a, **before the update, add two Python packages to your PyPI mirror:** `pyvmomi==8.0.3.0.1` (a source package: the mirror also needs `setuptools` and `wheel` to build it) and `six==1.17.0`; without them the build stops and the updater goes back.

New in 2.4a: [Security](#step-42-security-24a) (the Flow rules of each Prism Central on a map, Protections, Sources and changes, the **Security** right) and [reading a vCenter](#step-43-read-a-vcenter-24a) (clusters and their storage, ESXi hosts and their uplinks, switches and port groups with their VLANs, VMs; clusters ticked into Components; Network, Port groups). Migration 0024 only adds.

New in 2.3c: [the map of the whole company, Disaster recovery, Storage, Backup and replication, NDB and the Business view](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c), [the break-glass file](#step-40-the-break-glass-file-23c), [Check what people paste and New form from a sample](#step-41-check-what-people-paste-23c), and [your PC with one repository and bundles](#step-2-put-the-code-on-gitlab-or-github). Migrations 0021 to 0023 only add. Restore to any minute (pgBackRest) and the failover drill come in 2.5.

New in 2.3b: [the First start assistant](#step-37-first-start-23b), [Deployment and recovery](#part-6-deployment-and-recovery-23b) with one, two or three servers (the servers' SSH key, Add one server, Add two servers with PostgreSQL under Patroni and etcd, Make it the primary, Remove, `rebuild.sh`), [updates one server at a time](#each-new-version), [every server on your own PostgreSQL](#68-every-server-on-your-own-postgresql) and [Maintenance, Logs](#step-38-maintenance-logs-23b). Restore to any minute (pgBackRest), the break-glass export and the failover drill come in a later version.

New in 2.3a: [the moving address](#step-4-create-the-key-and-the-settings) of IT Factory from the first install, [the Maintenance view and its admins](#step-35-maintenance-admins-23a) (Updates, Add-ons, Replication, Database and Maintenance mode leave Administration), **Running tasks** at the bottom right of every page, [who may send Flow logs](#step-28-flow-logs-optional) (refused senders, Keep in step with Components, the firewall of each server), [the servers and the jobs](#step-17-logs-and-monitoring-optional) in Logs and monitoring, and [DNS namespaces](#step-36-dns-namespaces-optional-23a).

New in 2.2: the [Rocky Linux settings](#step-1-prepare-the-server) for a server sized for 5 Prism Centrals and 10,000 VMs, [Flow logs](#step-28-flow-logs-optional) (the hit logs of Flow Network Security, received over syslog, for VM traffic), and [ZTF for cluster deployment](#step-29-ztf-for-cluster-deployment-optional), both as add-ons off by default, turned on or off in **Maintenance, Add-ons**. [Ask for a subnet](#step-31-ask-for-a-subnet-optional), [AD passwords](#step-32-ad-passwords-optional), [Clusters to deploy](#step-33-clusters-to-deploy-optional) and [the Dependency map in three views](#step-34-the-dependency-map-in-three-views), with the pages of a cluster and of a VM.

</details>

| Part | What it does | Time |
|---|---|---|
| [Read this first](#read-this-first) | Decisions, warnings, what is not tested yet | 5 min |
| [Part 1. Deployment](#part-1-deployment) | From an empty Rocky server to a working IT Factory | 1 h |
| [Part 2. Testing](#part-2-testing) | Proves that it works and that it is safe | 45 min |
| [Part 3. Updates](#part-3-updates) | Install a new version from the browser or with `git pull`, or go back to the old one | 10 min |
| [Part 4. Migrations](#part-4-migrations) | To your own PostgreSQL, another server, or Kubernetes | 20 to 60 min |
| [Part 5. Replication and copies](#part-5-replication-and-copies) | Keep IT Factory when its server is lost: a second server, two app servers, exports to S3 | 30 min to 2 h |
| [Part 6. Deployment and recovery](#part-6-deployment-and-recovery-23b) | One, two or three servers from the browser, a new VM from the last export, every server on your own PostgreSQL (2.3b) | 30 min to 1 h |
| [Git](#git-keys-projects-and-copies) | SSH keys, a new GitLab project, keeping your PC, GitLab and the server in step, deleting | |
| [Help](#help) | Problems and their solutions | |

---

# Read this first

## Three things you cannot undo

1. **If you lose the master key, you lose every password.** It is one small file on the server, `/etc/it-factory/master.key`. Nobody can recover it. You save a copy in [step 4](#step-4-create-the-key-and-the-settings).
2. **Never keep the master key and the database backups in the same place.** Together they open everything. Apart, each one is useless.
3. **Before every update, make a backup.** Going back to an older version needs it ([Part 3](#part-3-updates)).

## Decisions made for you

| Subject | Decision | Why | To change it |
|---|---|---|---|
| Code | On your local GitLab. GitHub works the same way. | You asked for either. | [Step 2](#step-2-put-the-code-on-gitlab-or-github) |
| Installation | The server copies the code from Git and builds the image itself. | Nothing else to install: no registry, no runner. | [Option B](#option-b-the-image-comes-from-a-registry) |
| Database | PostgreSQL 18, in a container next to IT Factory. Its files are in `/var/lib/postgresql/18/docker`, on the Docker volume `it-factory_db18`. | Simplest start. | [Migration 1](#migration-1-to-your-own-postgresql-server) |
| Database network | The database publishes no port, and is alone with IT Factory on the internal Docker network `it-factory_database`: it cannot connect to anything, not the LAN, not the Internet, not even the server. From 2.2, the receiver of Flow logs (the same image, another command, no master key) is there too, to write its totals. On Kubernetes, a NetworkPolicy does the same. | If the database were ever broken into, it could not send data anywhere. | |
| Server size (2.2) | 4 vCPU, 16 GB, a 30 GB system disk, and a second disk (`sdb`) mounted on `/data`, where Docker keeps everything (`/data/docker`). 8 vCPU for 5 Prism Centrals and 10,000 VMs with Flow logs. CPU type of the host (Rocky Linux 10 needs x86-64-v3). `scripts/tune-rocky.sh` sets the rest, and undoes it. | The database and the images never fill the system disk; Docker does not start without `/data`, so it never starts on an empty folder. Rocky Linux 10 does not start on an older CPU model; the rest keeps syslog bursts and the database fast. | [Step 1](#step-1-prepare-the-server) |
| Flow logs (2.2) | Off. When on: a container `it-factory-flows` listens on port 5514, TCP and UDP, on the address of the server, and reads only the Prism Centrals you list. It keeps totals (by hour 14 days, by day 90 days), never the lines. | VM traffic on the Dependency map without an API that Prism Central does not have yet. Docker publishes the port past firewalld, so the receiver checks the senders itself. | [Step 28](#step-28-flow-logs-optional) |
| ZTF (2.2) | Off. When on: a container `it-factory-ztf`, built from ZTF 2.1.1 at its GitHub tag. It never gets the Docker socket and publishes no port; IT Factory gives it each job with a token on an internal network, the passwords of a run only in memory. | Cluster deployment with the Zero Touch Framework, without a runner VM. | [Step 29](#step-29-ztf-for-cluster-deployment-optional) |
| Ask for a subnet (2.2) | Off. When on: people ask in IT demands with a region, then its clusters, on one site or stretched across two to four sites (two production sites, and a witness site or a cloud); they never type a VLAN or a range. The team gives only a subnet an admin marked free, the smallest that fits; a stretched one only for a stretched demand. With an account set, **Give** also creates the subnet in Prism on each cluster ticked, through its own Prism Central. | The VLANs are already on the switches: IT Factory never computes a new range or VLAN (Jerem, 15 December). It calls only your Prism Centrals, over HTTPS. | [Step 31](#step-31-ask-for-a-subnet-optional) |
| IT operations (2.5a) | Admins only, and off until you choose the account that writes. Every step is shown before it is written. An approval by another admin is an option for each environment, off at first. | You asked for both (18 December). The accounts of the readings stay read only. | [Step 50](#step-50-it-operations-25a) |
| Add what the readings find (2.5a) | On at first for a Prism Central and a vCenter added from 2.5a. Off for those read before: from 2.5c, one button in **Administration, Components** turns it on for all of them. It adds in Components, Network and VPCs and overlay; nothing is changed or removed, and what you delete is not added again. Every user sees a subnet of Network. | You asked for it (18 December, 13:39). | [Step 24](#step-24-versions-from-prism-optional), [step 43](#step-43-read-a-vcenter-24a) |
| Sign-in | Active Directory, two servers, always encrypted. | You asked for it. | [Step 7](#step-7-connect-active-directory) |
| One directory per person | Someone who signs in through Active Directory **and** Authentik is two different people for IT Factory, with separate secrets and IP addresses. | Otherwise whoever manages Authentik could act as anyone. | Choose one for each person |
| Emergency account | On. It is the only local account. | You still get in if Active Directory is down. Every use is recorded. | `set-emergency-password --off` |
| SELinux | Stays on, and Docker uses it. | If someone breaks into a container, the rest of the server stays out of reach. Docker leaves this off unless you ask. | [Step 1.2](#step-1-prepare-the-server) |
| HTTPS | Self-signed at first, then your own certificate. | It works at once. | [Step 8](#step-8-install-your-https-certificate) |
| Certificates | An admin signs requests by hand on the Windows PKI. | Safe and simple. Automatic signing can come later. | |
| Dependency map | Everyone sees it. Only admins add and change components, also in Network. | You asked for it. | Hide a component: choose **Admins only** |
| Teams | A team is one or more directory groups. Being in a team also gives the User right. | Access by team, without new groups for each right. | [Step 12](#step-12-teams-approvals-and-projects-optional) |
| Approvals | An account can need someone's agreement before its password opens: admins, or the team you choose. Nobody approves their own request, and admins never need to ask. | Four eyes on the most sensitive passwords. | Edit the account |
| Managers | A third right, given to a directory group in **Groups and rights**, next to Admin and User. Admins and users who are also in that group get it too. A group with only this right lets its members sign in as users. | Critical projects need people who answer for dates, who are not always admins. | [Step 12](#step-12-teams-approvals-and-projects-optional) |
| Project dates | Written MM/DD/YYYY and picked in IT Factory's own calendar. Every project has a start and an estimated due date, changed at once by its owner and the admins. Only managers mark a project critical; a critical project gets a due date that managers change at once, and that others ask to change in **Approvals**. | Firm dates only where they matter, under the managers' control. | |
| Encryption in the database | Passwords and keys, and also user names (people and service accounts), display names, Activity, project history, links and files, API calls, certificates and requests. Host names, IP addresses and subnets stay readable. | A stolen database or dump is useless without the master key. | |
| Projects | Admins create them; users ask for them in **Approvals**. Each project has an owner (a person or a team) and an admin. | Track work next to the accounts and servers it touches. | |
| Categories and types | Categories of servers, accounts and components (2.5c), and component types, sit under main names (Infrastructure, Data…; Network, Compute…). Admins manage them in **Administration, Categories** and **Component types**; renaming one renames it everywhere it is used. From 2.5c, IT Factory gives Nutanix, AHV, ESXi, Hyper-V, VMware, DNS and Directory by itself; one you take off does not come back. | Short menus, even with many names. | [Step 11](#step-11-draw-the-dependency-map-optional), [step 14](#step-14-categories-optional) |
| Updates | From 1.0f, installed from **Maintenance, Updates** by a small updater service on the server, and only when signed by your own key, which never leaves your PC. A backup is made first, and an update that fails its checks goes back by itself. `git pull` keeps working. | Updates without a terminal, and nobody else can put code on your server, not even through IT Factory. | [Install updates from the browser](#install-updates-from-the-browser) |
| Clusters | From 1.1, **Administration, Components, New cluster** creates a cluster, its nodes and their controllers in one go: Nutanix AHV, VMware vSphere, Microsoft Hyper-V, Oracle RAC, Kubernetes, or any other. Each address says what it is for. Addresses in a subnet are taken there; a Kubernetes load balancer pool becomes an IPAM range of the cluster. Environments shows one row per cluster, with its parts under it. A CSV file per platform fills the form. | One form instead of a dozen, and a map that is right from the start. | [Step 15](#step-15-new-cluster-optional) |
| Subnet scan | Ping and the usual ports of each family, inside the subnet only, at most a /22. It never frees or overwrites an address. | Find what is already in use. | Admins change the ports on the subnet page |
| Wrong passwords | Five within 15 minutes, then a 30 minute pause (1.2). Wrong phone codes count the same way. | Stops guessing; 30 minutes is what PCI DSS asks. If Active Directory locks accounts after more than five, IT Factory always pauses first. | **General settings, Sign-in** |
| Sign out | After 15 minutes without activity (1.2), and after 10 hours in any case. | What PCI DSS asks. | **General settings, Sign-in** |
| Phone codes (MFA) | Off after the update. **General settings, Sign-in**: Nobody, Each person chooses, Admins, or Everyone. Codes of an authenticator app (TOTP): no Internet, no SMS, no other server. Never for the emergency account; sign-ins through Authentik or another provider use its own MFA. | Optional, as you asked. | [Step 16](#step-16-phone-codes-mfa-optional) |
| Syslog | Off. When on: TLS on port 6514 by default, the server certificate checked. Lines wait in memory (up to 10,000) when the server cannot be reached. | Your syslog server may be outside the lab: nothing crosses in clear text unless you choose it. | [Step 17](#step-17-logs-and-monitoring-optional) |
| Prometheus and Grafana | Off. When on: `/metrics` answers only with a token, shown once. Prometheus and Grafana are optional containers next to IT Factory, Grafana over HTTPS only, with no call home. | Numbers and sign-ins in Grafana, without opening the database. | [Step 17](#step-17-logs-and-monitoring-optional) |
| Sign-in page | The usual characters (1.3). An admin can put a picture (PNG, JPEG or WebP, up to 2 MB), a logo (up to 300 KB), a welcome text and a notice that people must accept before signing in. | Your own look, and the system use notice that banks and the military ask for (NIST 800-53 AC-8). The pictures are kept in the database and served by IT Factory itself: the page still loads nothing from outside. IT Factory reads them from their bytes, refuses SVG, and removes the photo details (EXIF, XMP). | **General settings, Sign-in page** |
| The two views (2.5e) | Each component type is in one view: **Management** runs the platform, **Application** runs for people. IT Factory adds the databases of NDB, the applications of the category AppType and the Kubernetes clusters. A user sees those of their teams. | You asked for it (18 December, 13:50), and validated the pictures (21:52). | **Component types** moves a type; [step 51](#step-51-the-management-view-and-the-application-view-25e) |
| Restore to any minute (2.5f) | Off. When on: every change of the database in a bucket of Nutanix Objects within a minute, encrypted, for 30 days. The key of the encryption is in the vault and in the break-glass file, never in the bucket. | A mistake made at 14:07 is undone at 14:06, not at last night's backup. It needs a bucket, and PostgreSQL restarts once. | [Step 52](#step-52-restore-to-any-minute-optional-25f) |
| Two servers: a lost primary that comes back (2.5f) | It steps aside by itself: it shows where IT Factory is, and changes nothing, until you press **Bring it back**. | Nutanix starts a lost VM again by itself: two servers would take changes. | [6.3](#63-add-one-server-way-2) |
| Processes that make the pages (2.6a) | One less than the processors of the server, 3 at most: 3 on a server of 4 vCPU. About 200 MB of memory each. Their connections to PostgreSQL are taken out of those of IT Factory: the sum does not change. | Python uses one processor for each process: with 200 people, the pages waited behind each other while the other processors slept. | `ITFACTORY_PAGE_WORKERS=` in `.env` (0 for none), then `sudo docker compose up -d` |
| Calls at a time (2.6a) | 4 on each Prism Central; 1, 2, 4, 6 or 8. Halved by itself when Prism Central says it is busy, then up again. | A reading of 2,000 VMs makes hundreds of calls. More at a time is faster, and more work for Prism Central. | The Prism Central in **Components**, **Edit**, **Versions from Prism** |
| Clean up by owner (2.5g) | **IT operations, Clean up, By owner**: the owner of each thing nothing uses, from Prism Central (who made it or owns it, when they are a login of your directory), then who asked for it in IT Factory, then the team of its cluster in Components. **Ask the owners** sends each one a question under IT demands; they answer **Delete it** or **Keep it** (with why). Only what can go is offered to delete; after 14 days with no answer, it goes with the reason of the change; Keep holds for 90 days. | Nothing goes that someone still needs, and the admins see why. | IT operations |
| VPCs and overlay | Admins only (1.3). Each VPC (Nutanix Flow) or Tier-1 gateway (NSX) is an address space of its own; the subnets of **Network** are the physical network. IT Factory refuses a routed range announced twice, a routed range on top of the physical network, and a floating IP outside its network or used twice. | The same range may live in two VPCs behind NAT, as in real overlays. | **Administration, VPCs and overlay** |
| Licences | Admins only (1.4). Seven usual products are there: Windows Server 2022 and 2025, Standard and Datacenter (each attached to every server of its category, such as `w2k22ServerStd`), VMware vCenter Server, VMware vSphere ESXi (clusters of a vCenter), Nutanix Cloud Infrastructure (a licence file linked to a Prism Central). | The serial number, the file, the renewal contact and the note are encrypted; the serial is never in the page data, and each **Show**, **Copy** and download is in **Activity**. | **Administration, Licences** |
| Live monitoring (2.7c) | Off, and its menu hidden. When on: every Prism Central and vCenter of Components each minute, the VMs every 5 minutes, HYCU if you add it; 7 days by the minute, 90 days by the hour. Reading only. | You know within a minute that something is broken, and who it affects. | **Administration, Live monitoring** ([step 69](#step-69-live-monitoring-27c)) |
| Machines for nkp (2.7d) | None: the first cluster of NKP is made from this server, as in 2.7b. With one machine ready, `nkp` runs there, one job at a time for each machine. IT Factory signs in with a key of its own, sealed in its database; on the machine, its user may run one program with `sudo`, and nothing else. | The program `nkp` is as strong as root where it runs: not on the server of the vault. | [Step 71](#step-71-the-machines-for-nkp-27d) |
| Files, Object storage, the library, AD resets, passwords of Prism (2.7e) | Nothing changes until you ask: Files and Object storage are read with the reading of each Prism Central; `LIBRARY_SHARED=yes` in `.env` only when the folder of the library is the same network folder on every server; Reset an AD password is off (**Administration, Directories, Passwords**); the passwords of Prism are read only |
| Cluster booking | Everyone (1.5). No cluster can be booked until an admin opens it in **Cluster booking, Clusters**. Longest booking: 30 days. Deployment choices: NKP (Kubernetes), NDB (databases), Objects, Files, Flow Virtual Networking, AOS or AHV upgrade tests, Customer demo, Other. A booking that crosses another waits for an admin who did not ask. | Lend the lab clusters without double bookings; admins only answer the conflicts. | **Cluster booking, Clusters** |

## What is tested, and what is not

| Tested | Not tested yet |
|---|---|
| The application, with 2265 automated tests and checks in a real browser for sign-in, vault, map (clusters, nodes, switch ports, focus, new tabs), New cluster (Nutanix through the form, Kubernetes through a CSV file) and Environments by cluster, phone codes (set up, recovery codes, wrong codes, reset), Logs and monitoring (syslog to a real listener, /metrics with its token, Grafana and Prometheus files), ways in, New cluster from a scan, component types and categories, teams, approvals, projects, critical projects, subnet import and scan, the sign-in page and VPCs (1.3), licences (1.4), cluster booking (1.5), scans of every subnet, Network of the nodes, How to access its parts and the Categories list (1.6), Edit the whole cluster, network cards, text size and font, column widths and Export filters (1.7), the AHV bond modes, trunk network cards and Versions (1.8), the network of the nodes in Edit the whole cluster and the switches that follow it (1.8a), IT demands from the designer to done, Versions from Prism (with Prism's answers played from its official client), the address of IT Factory, and code quality checks (1.9), and trusting the CA of a server, from a Prism error too (1.9a), and the automation of IT demands against a stand-in Prism Central and a webhook over HTTPS (1.9b; the AWX step was removed in 2.2), the Replication page and the exports to a stand-in S3 endpoint that checks every signature (2.0), and for 2.2 the new name (backup files, the label of the keys, the header of requests, the signing key), the Flow logs receiver (TCP and UDP framing, JSON and key=value lines, the allow-list, totals by hour and day, folding above 100,000 pairs, cleaning, health and metrics) and the ZTF job server with a stand-in `ztf` command (token, one job per cluster, passwords masked in the log, stop, refusals). Ask for a subnet (2.2): regions from the Prism Centrals, free subnets that cannot take addresses, stretched subnets checked against their regions, the smallest free subnet that fits, a stretched one never for a one-site demand, giving by hand, release only when nothing uses it, stretched on three sites and refused on five, Create in Prism against a stand-in Prism Central (the v4 body with the pool and the DNS, a 429 sent again with the same request id, a subnet already there, a failed task, a cluster not found, a Prism Central name the DNS does not know, Create in Prism again, the password never on the demand nor in Activity), checked in a real browser as a user, a manager and the team (three sites, one cluster failed then created again). AD passwords (2.2): against a real Samba Active Directory (password rules, an expired or must-change password changed at sign-in, My AD password refused by the history, the rights check of an OU, a locked or disabled account), and in a real browser. Clusters to deploy (2.2): against stand-ins of a Foundation VM, Foundation Central, the image server, Prism Element, the BMCs (Redfish) and a CVM (SSH), with the real ZTF job server and a stand-in `ztf`: each method, Check before running (a node refused, a node off, a changed certificate, a cluster still on the VIP), a failed imaging, a destroy that fails, re-image and keep, no password in a step, Activity or the database, and in a real browser as an admin and as the person who booked. Maintenance, Add-ons (2.2): the real updater turning an add-on on and off with setup scripts that only print, nothing else ever run, a failure and an updater that does not pick the request up, Activity once, the settings of Flow logs and the health of the receiver, and in a real browser with the real updater. The Dependency map (2.2): categories, disks, hosts, protection policies, protection domains through Prism Central, VPCs, each against a stand-in Prism Central, a part refused keeping what was kept; Open a VM, the page of a VM (its subnets in Network, IPAM pool or static, what protects it, its traffic), VM traffic by AppType from Flow logs totals, a hidden component's traffic hidden; each VM's address in its subnet, an address taken by hand kept; VMs made components; overlay subnets from Prism with the checks of Add a VPC; in a real browser as a user and an admin, and in the demo. The demo: the menu entry on every page, its own window, an admin gets both views and a user only hers, no secret in the recordings, and nothing sent to the API (a change in the demo was checked against the real server: maintenance stayed off). Streaming replication was played on PostgreSQL 18.7 with the same certificate, pg_hba.conf, role, slot and pg_basebackup options as the script: TLS only, live changes, a read-only standby, promotion. A database made by the real 1.4 then opened by 1.5: nothing changed, the bookings start empty. Updates from the browser, with the real updater, real Git and real SSH signatures; Docker, the backup and `check.sh` were played by small scripts. Every test ran on PostgreSQL 18.7; GitLab and GitHub run them again on PostgreSQL 18 at each push. The 2.2 add-on images were not built in my workspace (no Docker there): their files were checked with `docker compose config`, `bash -n` and ShellCheck, so build them once with Test 1 and steps 28 and 29. The `/data` disk of step 1.0 (mount, `data-root`, Docker waiting for `/data`, SELinux labels) was checked in the guide and with `tune-rocky.sh check`, not on a real Rocky Linux 10 server: run its Check once. For 2.3b: Add two servers, a switchover, a lost leader (a new leader within 28 seconds, no confirmed change lost), a majority lost (read-only, then back), Remove and Add again, and a backup and a restore with three servers were played by `ha.sh` itself on a real etcd 3.6.18 and Patroni 4.1.6 cluster (95 checks; PostgreSQL 16 there, 18 in the image); Add one server, the servers' key, updates one server at a time, `rebuild.sh` and the move of every server to your own PostgreSQL with stand-ins for Docker and SSH; First start, Deployment and recovery and Logs in a real browser, with a stand-in updater for the page and the real logs service. For 2.3c: the map of the whole company (every level, Focus, Go to, Who can talk, the cut of each person's rights), Places and links; Disaster recovery against two stand-in Prism Centrals (the plans of both shown once, Look and fix, categories and protection policies in v4 with If-Match, v3 recovery plans with their spec_version, a request approved by another person then written, an owner taking a VM out); Storage, Backup and replication; NDB against a stand-in NDB; the Business view (a person with only the Business right reaches nothing else); the break-glass file (its phone code, five wrong codes, the file opened offline in a real browser: nothing shown with a wrong password, no request sent); Check what people paste (JSON, YAML, cloud-init against its official schema, shell scripts with ShellCheck, Windows answer files, kickstart; a secret found is named, never shown) and New form from a sample; each new page in a real browser and in the demo; the automation tutorials replayed against a stand-in Prism Central. What is written from the API documents and not yet seen on real gear is listed at the end of [step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c) | Your own Active Directory. I used a Samba one: nested groups, two servers, disabled accounts |
| IT operations (2.5a): every operation written, read again and undone on two stand-in Prism Centrals that check each body against the fields of Nutanix's own v4.0 packages, and in a real browser | IT operations on your real Prism Centrals: start with `prism-check` ([step 50](#step-50-it-operations-25a)), then the test guide |
| The DNS records of Active Directory (2.6k): read, added, changed, removed and undone, with the plain account and with an account that has rights on the zones only, on a real Samba domain controller with its own DNS, which was asked after each change | A Windows domain controller. The records are written as Microsoft describes them (MS-DNSP), but begin with a name made for the test: [step 61](#step-61-the-dns-records-of-active-directory-26k) |
| The clusters of NKP (2.7a): the list, the pools, a node that stops, a node on the way, an upgrade that runs and one that stopped, a cluster that does not answer, on stand-in API servers. The fields of the pools and of the machines are those of the public code of Nutanix (cluster-api-runtime-extensions-nutanix) and of Cluster API; the pages in a real browser | A real NKP: `NKPCluster` and `UpgradePlan` are read as the public pages on 2.18 and 2.19 show them. If a page does not say what `kubectl get nodes` says, tell me |
| The container registry (2.7b): for real on a server in Docker, turned on from the page through the updater, two small bundles sent with mindthegap 1.26.4 (the program inside `nkp push bundle`), pulled by a Docker as a node does, a push with the account that only reads refused, a password changed, the application made again while it runs, off and on | A real bundle of NKP, of many GB, and the real `nkp`: its options are read from its own `--help`, and a missing one stops before anything runs. Docker Hub with a real account |
| The changes of NKP (2.7b): new cluster, pool, nodes, upgrade, approvals and refusals, the first cluster from this server, on stand-in API servers and a stand-in program `nkp` with the options of the public pages | A real NKP: begin with a test cluster, one node more in a pool. The first cluster has never run with the real `nkp` |
| Live monitoring (2.7c): two Prism Centrals, a vCenter and a HYCU played by stand-ins that answer with the fields of the packages of Nutanix (monitoring 4.3.3, clustermgmt 4.4.2, vmm 4.4.1) and of the vSphere library; a way of asking that is refused, a source that stops, one that is busy, the limits, who sees what; the pages in a real browser, wide and on a phone | Your Prism Centrals, your vCenter and your HYCU: compare one VM and one host with what their own pages say at the same minute. The fields of HYCU come from its guide and from public plugins, since its own description is only on the controller |
| The machines for nkp, the form and the library (2.7d): the program that runs on a machine (`itfactory/nkpkit/box.py`) for real in my workspace, with a stand-in `nkp`: set-up, a job that ends, one that stops, one that is stopped, two machines side by side; SSH and `sudo` are played. The images, the category and the addresses on stand-in Prism Centrals that check each body against the packages of Nutanix (vmm 4.4.1, prism 4.4). The link of Nutanix on a stand-in site: the link is in no table and no log. The pages in a real browser, wide and on a phone | A real VM with Podman and `systemd-run`, the real `nkp`, a real Prism Central (the category on an image, an image copied from IT Factory) and the real `download.nutanix.com`: tests 280 to 285 |
| Files and Object storage, the shared library, the inbox, the build sets, AD resets, the passwords of Prism (2.7e): Files, Objects and the system users on stand-in Prism Centrals; the policy of a bucket on a stand-in S3; the step **What NDB asks of the VM** for real on Ubuntu 24.04; the reset of an AD password with the directory played; every page in a browser, wide and on a phone | A real Nutanix Files, Objects or S3 endpoint; a real NFS folder for the library; PostgreSQL 17 built for real; Rocky Linux for the NDB step, and the real `ndb_linux_prechecks.sh`; a real Active Directory for the reset; a real Prism Central for its system users |
| The projects of Prism Central 7.6 (2.6k): the categories and the policy made in the project of the VMs, on a stand-in that refuses as your Prism Central did, each body checked against Nutanix's own packages (prism 4.4, vmm 4.3, microseg 4.3) | Your Prism Central: begin with a policy for one test VM, in Monitor |
| Golden images (2.6k): MySQL 8.0.45, MariaDB 11.8.4 and MongoDB 8.0.23 built on a VM with Ubuntu 24.04, with their tests, a restart, the server to use now, and the registration mode; MariaDB also through the pages, over SSH; with MySQL, a second server took over when the first one was killed, and no row was lost | Rocky Linux, the exact versions that are marked in [step 58](#step-58-build-a-golden-image-for-ndb-26g), and NDB itself |
| DevOps tools (2.6j): each kind of tool on a stand-in that answers as its documentation says; the icons with big, wide, tiny, turned and damaged pictures in a real browser; the versions of the library read for real on GitHub and PyPI | A real AWX, GitLab, Harbor or any other tool: begin with **Add a tool** and its address only. The version lists of PostgreSQL, HAProxy, Rocky Linux, Ubuntu, Oracle Linux and kubectl on their real sites, and a file taken from the archives of Rocky Linux and MySQL |
| What 2.5d reads and writes: lists of 5,300 VMs and 1,150 subnets, pages refused for too many calls, a list cut before its end, volume groups on a VM, over iSCSI, of Kubernetes and of NDB, on the stand-in Prism Centrals; port groups on a stand-in vCenter that answers with the types of pyVmomi | The delete of a volume group on your Prism Centrals, and port groups on a real vCenter: begin with one made for the test |
| Restore to any minute (2.5f), in its real containers on one, two and three machines of my workspace, against a stand-in of Objects: a second chosen, the comparison, the switch, a server that joins later, a change of primary, and a lost server made again from the bucket alone; the failover drill with two and with three servers, also with Restore to any minute on, a lost primary that comes back, **Bring it back**, a second server removed (nothing of it stays), and a file of the bucket damaged on purpose | PostgreSQL 18 with its own package of pgBackRest, which your server gets from `apt.postgresql.org`: my workspace has PostgreSQL 16 and pgBackRest 2.50, from Ubuntu. Your Nutanix Objects, its speed, and the size of your database: do one restore the first week |
| What 2.5e reads: an NDB on one VM, with agents on several clusters, and in high availability, with its databases and clones, on answers in the shape of Nutanix's own Ansible collection; a management cluster and those it deployed (Cluster API); an NSX Manager on a stand-in with the answers of the reference of its API | The names of the VMs of your NDB, when they say nothing of their part: **Change it** on its page. A real NSX Manager: you plan one |
| The screens of 2.5g, in TypeScript and React: every page and button of the demo compared with 2.5f in a real browser, as an admin, a user and a maintenance admin (1,146 states); the speed over a link of 20 Mbit/s with 20 ms of delay: the first visit 0.75 s and 277 KB (2.5f: 2.3 s and 3.5 MB) | Your own browsers: Part 8 of the test guide |
| Scale (2.6a), on a lab of 5 Prism Centrals, 20 clusters, 10,000 VMs, 300 subnets and 300 accounts, with 200 people who click every 4 to 16 seconds, for a minute: 1,741 clicks, no error, half in 45 ms, 95 % in 205 ms, the slowest 0.6 s, on a machine of 2 processors that also ran PostgreSQL and the 200 people; a page process killed while people work | Your own Prism Centrals with many calls at a time: begin with 4, and look at **Asked again** on their page |
| Clean up by owner (2.5g): the owner from Prism Central (who made a security policy, the owner of a container, a recovery plan, a protection policy or a category), from the demand of a subnet, from IT operations and from the team of a cluster; a login of the directory before its first sign-in; the ask, the answers, **Keep it** with a note, a late answer, the reminder, and the delete refused while an owner has not answered; in a real browser | The owners that your Prism Centrals give: read each Prism Central once after the update, then open **Clean up, By owner** |
| Phone codes and the clock (2.5g): a code from a phone that is minutes off is refused with how far off it is; `scripts/check.sh` on a server whose clock is not synchronized | The clock of your own server: `sudo bash scripts/check.sh` |
| Every Docker command of this guide: install, go back, backup, restore, move | The official images `python:3.13-slim` and `postgres:18`. My workspace cannot download them, so I used equivalents. PostgreSQL 18 itself: run Part 2 on your server |
| SAML and OpenID Connect, with a provider played by the tests, including forged answers | Your Authentik, your Windows PKI, your GitLab, a real Rocky Linux 10 server and its SELinux. The updater building and restarting real containers. The Prometheus and Grafana containers of `scripts/setup-monitoring.sh` and the Helm ServiceMonitor: their files were checked, not run. A real phone app: codes were computed as the apps do (RFC 6238 test values) |
| Several servers and a lost one (2.5e), on two and three machines of my workspace with their own Docker, SSH and Keepalived, PostgreSQL, Patroni and etcd: add, change of primary, loss and failover, remove, add again, a read-only server, an update from the page, and a lost server made again with `rebuild.sh` from a stand-in of Objects ([Part 6](#part-6-deployment-and-recovery-23b)) | The same on your own VMs: Docker installed by `dnf` over SSH, SELinux, firewalld, the official images, and your Nutanix Objects. Try it on test VMs first |
| API forms, with a pretend API server | Real Nutanix, Harbor and Proxmox servers; a real Foundation VM, Foundation Central, BMC and CVM for Clusters to deploy |
| The Kubernetes files, checked against the official Kubernetes description | A real Kubernetes cluster |

**So: do Part 2 before you put real passwords in it.**

## Names used in this guide

Replace them with yours.

| What | In this guide |
|---|---|
| Address of IT Factory | `it-factory.myhomelab.local` |
| Rocky server | `192.168.1.60` |
| Moving address of IT Factory (2.3a): a free address of the same subnet | `192.168.1.70` |
| GitLab project | `gitlab.myhomelab.local`, `jerem/it-factory` |
| Domain controllers | `dc01.myhomelab.local`, `dc02.myhomelab.local` |
| Service account in Active Directory | `svc-it-factory` |
| Groups | `GG-ITFactory-Admins`, `GG-ITFactory-Users`, and `GG-ITFactory-Managers` for critical projects |

From 2.5a, the menu of **Administration** is in groups. Where this guide says **Administration, Components**, open **Infrastructure** first:

| In the menu | Its pages |
|---|---|
| **First start**, **IT operations**, **Certificates**, **IT demand forms**, **Activity** | Pages of their own |
| **People** | Directories, Groups and rights, Teams |
| **Infrastructure** | Components, Component types, Categories, Places and links, Clouds, Cluster deployment, Licences |
| **Network** | Subnets and VLANs (the page **Network** of this guide), DNS, VPCs and overlay |
| **Settings** | General settings, Export, Logs and monitoring |

**Check a file** is in the main menu from 2.5a, for everybody.

---

# Part 1. Deployment

## Step 1. Prepare the server

**Where:** the Rocky Linux 10 server.

**On Nutanix AHV, the quick way (2.3b):** create the VM from the Rocky Linux 10 GenericCloud image, with the sample cloud-init file [`deploy/cloud-init/it-factory-server.yaml`](deploy/cloud-init/it-factory-server.yaml) in **Guest Customization, Cloud-init (Linux), Custom Script**. First edit its top: the name (`itf-1`), the address, the password of `sysadmin`, and, without Internet, the mirrors. At the first boot it sets the name, the address and the user, then does steps 1.0, 1.1 and 1.2 below without questions (the second disk on `/data`, Docker in `/data/docker` with SELinux, the packages, the upgrade), and restarts once. Then sign in as `sysadmin`: `cat /etc/it-factory-prepared` says what it did (its log: `/var/log/it-factory-prepare.log`). Do the CPU settings below before the first start, then go on with step 1.3.

**Size of the VM** (2.2):

| | Your server | 5 Prism Centrals, 10,000 VMs, Flow logs on |
|---|---|---|
| vCPU | 4 | 8 |
| Memory | 16 GB | 16 GB |
| System disk (`/`: Rocky Linux, `/opt/it-factory`, the nightly backups) | 30 GB | 30 GB |
| Second disk, `sdb`, mounted on `/data` (Docker in `/data/docker`: images, the database, the traffic totals, the add-ons) | 100 GB | 200 GB |
| Network card | 1, with 2 queues | 1, with 4 queues |

The nightly backups stay on the system disk, apart from the database: if one disk is lost, the other still has a copy. Copy them off the server too (Step 9).

The CPU type matters: Rocky Linux 10 needs x86-64-v3 (AVX2), and the encryption of every secret uses AES-NI. On Nutanix AHV, with the VM off, from a CVM (as `nutanix`):

```bash
read -rp "Name of the VM in Prism: " VM
acli vm.update "$VM" cpu_passthrough=true
acli vm.nic_get "$VM"
```

Then, with the MAC address the last line shows, give its card 4 queues: `acli vm.nic_update "$VM" <that MAC> queues=4` (2 for a lab). On Proxmox, set its CPU type to `host`.

**1.0 The disk `/data`, for Docker**, before Docker is installed. The first command formats only a disk with nothing on it, and stops otherwise:

```bash
lsblk -dno NAME,SIZE,TYPE | awk '$3 == "disk"'
read -rp "Second disk, as listed above (such as sdb): " DISK
[ -b "/dev/$DISK" ] && [ -z "$(lsblk -no FSTYPE,MOUNTPOINT "/dev/$DISK" | tr -d ' \n')" ] && sudo mkfs.xfs -q -L data "/dev/$DISK" && echo "Formatted /dev/$DISK" || echo "Stop: /dev/$DISK is not an empty disk."
```

Then mount it on `/data`, tell Docker to keep everything in `/data/docker`, and stop Docker from starting when `/data` is not there:

```bash
grep -q 'LABEL=data' /etc/fstab || echo 'LABEL=data /data xfs defaults,noatime,nofail 0 0' | sudo tee -a /etc/fstab
sudo mkdir -p /data && sudo systemctl daemon-reload && { mountpoint -q /data || sudo mount /data; } && sudo mkdir -p /data/docker
sudo mkdir -p /etc/docker /etc/systemd/system/docker.service.d
printf '{\n  "data-root": "/data/docker",\n  "selinux-enabled": true\n}\n' | sudo tee /etc/docker/daemon.json
printf '[Unit]\nRequiresMountsFor=/data\n' | sudo tee /etc/systemd/system/docker.service.d/it-factory-data.conf
df -h /data
```

The last line shows the size of the second disk on `/data`.

Why `nofail` and `RequiresMountsFor`: if `sdb` is missing one day, the server still starts and you can sign in to it, but Docker stays stopped. Without this, Docker would start on an empty `/data/docker` on the system disk, and IT Factory would come up with an empty database.

**1.1 Install Docker.** The first line matters on Rocky Linux 10: without `kernel-modules-extra` and `iptables-nft`, Docker cannot set up its network and does not start.

```bash
sudo dnf install -y kernel-modules-extra iptables-nft git openssh-clients dnf-plugins-core openssl
sudo dnf remove -y podman runc     # they conflict with Docker; nothing happens if they are absent
sudo dnf upgrade -y
sudo reboot
```

```bash
sudo dnf config-manager --add-repo https://download.docker.com/linux/rocky/docker-ce.repo
sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin policycoreutils-python-utils
sudo semanage fcontext -l -C | grep -q '^/data/docker = /var/lib/docker' || sudo semanage fcontext -a -e /var/lib/docker /data/docker
sudo restorecon -R /data/docker
sudo systemctl enable --now docker
```

Then start Docker cleanly and check that it answers, even if you saw no error:

```bash
sudo dnf install iptables-nft &&
sudo systemctl restart firewalld &&
sudo systemctl reset-failed docker.service &&
sudo systemctl start docker.service &&
sudo docker -H unix:///var/run/docker.sock info
```

You see a `Client:` part, then a `Server:` part. If a line fails, the next ones do not run: see [Docker does not start](#docker-does-not-start).

**1.2 Keep SELinux on, and let Docker use it.** Rocky Linux turns SELinux on by itself, but Docker does not use it for its containers unless you ask: `"selinux-enabled": true` in `daemon.json` (step 1.0) asks for it. The `semanage` line of step 1.1 gives `/data/docker` the SELinux labels of `/var/lib/docker`, the folder Docker uses by default.

```bash
getenforce
sudo docker info --format '{{.DockerRootDir}} {{.SecurityOptions}}'
```

You see `Enforcing`, then `/data/docker` and a list with `name=selinux`.

> **If other containers already run on this server**, the setting applies to them too. Those that use a folder of the server need `:z` after its name, or they get `Permission denied`.

There is nothing else to set: the files of IT Factory already carry their SELinux label, and Docker may use any port.

**1.3 Give it a name**, on its **moving address** (2.3a): a free address of the server's subnet, which this server holds from [step 4](#step-4-create-the-key-and-the-settings). Add the reverse record (PTR) too: subnet scans use it to name what they find.

| Your DNS | Command |
|---|---|
| FreeIPA, on an IPA server after `kinit admin` | `ipa dnsrecord-add myhomelab.local it-factory --a-rec=192.168.1.70 --a-create-reverse` |
| Windows, in PowerShell | `Add-DnsServerResourceRecordA -ZoneName myhomelab.local -Name it-factory -IPv4Address 192.168.1.70 -CreatePtr` |

The reverse zone of the subnet must exist. On FreeIPA, if it does not: `ipa dnszone-add --name-from-ip=192.168.1.0/24`.

**Check:**

```bash
sudo docker info --format '{{.DockerRootDir}} {{.SecurityOptions}}'
systemctl show docker -p RequiresMountsFor
sudo docker run --rm hello-world
getent hosts it-factory.myhomelab.local dc01.myhomelab.local dc02.myhomelab.local
```

You see `/data/docker` with `name=selinux`, then `RequiresMountsFor=/data`, then `Hello from Docker!`, then three addresses. There is nothing to open in the firewall: Docker opens ports 80 and 443 itself.

## Step 2. Put the code on GitLab or GitHub

**Where:** your PC, then the server.

**2.1 Create an empty project.** Untick **Initialize repository with a README**: with a README, GitLab refuses your first push (see [Start a new GitLab project](#start-a-new-gitlab-project) if it already has one).

| | Local GitLab | GitHub |
|---|---|---|
| Where | New project, Create blank project | New repository |
| Visibility | Private | Private |
| Address used below | `git@gitlab.myhomelab.local:jerem/it-factory.git` | `git@github.com:jerem-nuta/it-factory.git` |

Is your address different? Use yours instead, here and in 2.2. Since 2.4f the code of IT Factory lives on GitHub, `jerem-nuta/it-factory`, private (Jerem, 18 December 2026): the new install of 2.2 and the server's key of 2.3 use it, and GitLab can stay as a second remote.

**2.2 Send the code.** On your PC, IT Factory is one Git repository with its whole history: `C:\Users\jerem\Documents\NUTANIX\it-factory\it-factory` (from 2.3c; until 2.3b, `.git` and the code in `sources` were apart, and that layout is no longer used). Each new version then comes as a small bundle of its new commits, pulled into it: [Each new version](#each-new-version). The commands work in Git Bash and in MSYS2 UCRT64: the paths are written in full, because `~` is not the same folder in both.

> **Never unzip a handover into this folder.** It would replace `.git/config` (your remote and your name) and could drop your signed `release-*` tags. Unzip each handover in a folder of its own, such as `C:\Users\jerem\Documents\NUTANIX\handover-2.3c`, or copy only its `documents` folder.

**If your GitLab project already holds IT Factory** (it shows `main` and the tag `v2.3b` or later), clone it. Do not run `git init`: that starts a second history, and the next bundles would not fit it.

```bash
mkdir -p /c/Users/jerem/Documents/NUTANIX/it-factory
cd /c/Users/jerem/Documents/NUTANIX/it-factory
git clone git@gitlab.myhomelab.local:jerem/it-factory.git
cd it-factory
git config user.name "admin"
git config user.email "admin@emeagso2026.local"
git config core.autocrlf false
git config core.filemode false
git log --oneline -1 v2.3b
```

It holds the versions you pushed. A newer one comes as a bundle: pull it as in [Install a new version](#install-a-new-version).

**If it is a new, empty project, or your repository is several versions behind** (from 2.4e): start from the full package of the version, `it-factory-2.7f-full.bundle`. It holds the whole history and needs nothing from your folder. Close any editor open on `C:\Users\jerem\Documents\NUTANIX\it-factory\it-factory` first. These lines make a new copy beside your folder, keep your folder as `it-factory-before-2.7f`, and send everything to GitHub:

```bash
cd /c/Users/jerem
git clone -c core.autocrlf=false -c core.filemode=false -b main /c/Users/jerem/Downloads/it-factory-2.7f-full.bundle /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory-2.7f
cd /c/Users/jerem/Documents/NUTANIX/it-factory
{ [ ! -e it-factory ] || mv -T it-factory it-factory-before-2.7f; } && mv -T it-factory-2.7f it-factory && cd it-factory
git bundle verify /c/Users/jerem/Downloads/it-factory-2.7f-full.bundle
git remote set-url origin git@github.com:jerem-nuta/it-factory.git
git config core.sshCommand "ssh -i /c/Users/jerem/.ssh/id_ed25519"
git config user.name "admin"
git config user.email "admin@emeagso2026.local"
git describe --tags
git push origin main 'refs/tags/v*'
```

**Check:** `git bundle verify` ends with `is okay`, `git describe --tags` says `v2.7f`, and the push ends without `rejected`. Your old folder stays as it was, in `it-factory-before-2.7f`: copy from it what you changed by hand, if anything. The first line is `cd /c/Users/jerem` on purpose: Git refuses to work in a folder that holds a broken `.git` (`cannot chdir to '../sources'`). If the fourth line says `Permission denied` or `Directory not empty`, a window still uses the folder, or `it-factory-before-2.7f` already exists: close that window or rename that folder, then run the lines again from the third. They go on from where they stopped.

**Until 2.4d,** a new project started from the `it-factory` folder of the handover, which holds the whole history too. Unzip the handover first (Windows has `tar`, MSYS2 has no `unzip` by default):

```bash
mkdir -p /c/Users/jerem/Documents/NUTANIX/handover-2.3c /c/Users/jerem/Documents/NUTANIX/it-factory
cd /c/Users/jerem/Documents/NUTANIX/handover-2.3c
/c/Windows/System32/tar.exe -xf /c/Users/jerem/Downloads/it-factory-handover-2.3c.zip
cp -r it-factory /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
git checkout main
git config user.name "admin"
git config user.email "admin@emeagso2026.local"
git config core.autocrlf false
git config core.filemode false
git remote remove origin 2>/dev/null; git remote add origin git@gitlab.myhomelab.local:jerem/it-factory.git
git push -u origin main 'refs/tags/v*'
```

`user.email` names you in GitLab and signs the updates ([Install updates from the browser](#install-updates-from-the-browser)): keep the same one. The tag `v2.3c` names this version: `scripts/sign-update.sh` signs the next one from it.

Your PC needs its own SSH key in GitLab first: see [Your PC's key](#your-pcs-key).

| If it says | Then |
|---|---|
| `remote origin already exists` | Write `git remote set-url origin` instead of `git remote add origin` |
| `The project you were looking for could not be found` | The project does not exist, its address is different, or your account may not use it. `ssh -T git@gitlab.myhomelab.local` shows your account |
| `Permission denied (publickey)` | Your SSH key is not in GitLab or GitHub: add it ([Your PC's key](#your-pcs-key)). With GitHub from Git Bash, its `ssh` may look for the key in its own home and not in `C:\Users\jerem\.ssh` (2.4f): in the repository, `git config core.sshCommand "ssh -i /c/Users/jerem/.ssh/id_ed25519"`, then push again |
| `ssh: connect to host github.com port 22: Connection timed out` | Port 22 is closed on the way out: use GitHub's port 443. On your PC, in the repository: `git config core.sshCommand "ssh -i /c/Users/jerem/.ssh/id_ed25519 -o Hostname=ssh.github.com -p 443"`. On the server: `sudo git -C /opt/it-factory config core.sshCommand 'ssh -i /root/.ssh/it-factory -o Hostname=ssh.github.com -p 443'` |
| `rejected ... (fetch first)` | The project is not empty, usually because GitLab created a README. See [Start a new GitLab project](#start-a-new-gitlab-project) |
| `cannot chdir to '../sources'` | That is the layout of 2.2. In that folder, `git config --unset core.worktree`, or start again from a clone as above |
| `tar.exe: Error opening archive` | The zip is not in `C:\Users\jerem\Downloads`, or has another name: `ls /c/Users/jerem/Downloads/*.zip` |

> **Do not push into an older project with other commits.** Git would mix both histories. Use a new empty project, and keep the old one or delete it ([Delete](#delete)).

The master key, the `.env` file and the backups can never be pushed by mistake: `.gitignore` excludes them.

**2.3 Let the server read it.** Do not skip this: without it, step 3 asks for a password, and none works. On the server, create a key that can only read this project:

```bash
sudo mkdir -p -m 700 /root/.ssh
sudo ssh-keygen -t ed25519 -N '' -C it-factory-server -f /root/.ssh/it-factory
sudo cat /root/.ssh/it-factory.pub
```

Copy the line it prints into the project:

| Local GitLab | GitHub |
|---|---|
| Settings, Repository, Deploy keys, Add new key. Leave "Grant write permissions" **off**. | Settings, Deploy keys, Add deploy key. Leave "Allow write access" **off**. |

**Check:**

```bash
sudo ssh -T -i /root/.ssh/it-factory git@github.com
```

Accept GitHub's fingerprint the first time, after comparing it: `SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU` (ED25519). You see `Hi jerem-nuta/it-factory! You've successfully authenticated, but GitHub does not provide shell access.`, without being asked for a password. For your local GitLab, use `git@gitlab.myhomelab.local`: you see a welcome message.

If it asks for a password, GitLab does not know this key, or it is not enabled on this project: see [When GitLab asks for a password](#when-gitlab-asks-for-a-password).

## Step 3. Copy the code to the server

**Where:** your PC, then the server.

**3.1** On your PC, in the same terminal as in 2.2. This prints the next command, with the address of your project in it:

```bash
echo "sudo git -c core.sshCommand='ssh -i /root/.ssh/it-factory' clone $(git remote get-url origin) /opt/it-factory"
```

**3.2** On the server, paste the line it printed. Then:

```bash
cd /opt/it-factory
sudo git config core.sshCommand 'ssh -i /root/.ssh/it-factory'
```

**Check:** which version came? The server takes the one that is on GitHub (or GitLab), not the one on your PC:

```bash
sudo git describe --tags
```

It says `v2.7f`. An older version, such as `v2.4e`: your last push went somewhere else, or did not go (Jerem, 18 December: GitLab had 2.5a, GitHub still 2.4e). On your PC, `git remote -v` must show the address the server clones from, and `git push origin main v2.6j` must end without an error. Then on the server: `sudo git pull --ff-only --tags`.

## Step 4. Create the key and the settings

**Where:** the server, in `/opt/it-factory`.

```bash
cd /opt/it-factory
sudo bash scripts/setup.sh
```

It asks two questions. Type each answer and press Enter. Do not paste a block of commands while it asks: the first question would take an empty line (2.4f, from the first install).

- **The name of IT Factory,** such as `it-factory.emeagso2026.local`.
- **The moving address** (2.3), below.

**The moving address** of IT Factory (2.3) is a free address of this server's subnet, held by Keepalived on this server, even when it is the only one. Point the DNS name `it-factory.myhomelab.local` to it, and the syslog of each Prism Central (Flow logs), never to the server's own address: when a server is added, removed or lost (2.3b), the address moves and nothing else changes. Press Enter to install without one, and add it later: `read -rp "Moving address: " VIP && sudo bash scripts/ha.sh vip "$VIP"`.

> **Save the master key now.** Show it with the command below, and keep a copy in a safe place that is not this server and not next to the backups.
>
> ```bash
> sudo cat /etc/it-factory/master.key
> ```
>
> Copy it from your screen only: never into a chat, a ticket or an email. If it went anywhere else, make a new one now, while IT Factory holds no data: `sudo rm /etc/it-factory/master.key`, then `sudo bash scripts/setup.sh` again.

**Check:** the last line of the script starts with `Ready.` Running the script again is safe: it never replaces an existing key.

## Step 5. Start IT Factory

**Where:** the server, in `/opt/it-factory`.

**Without Internet,** first give the build your own copies (2.4e): the images `python:3.13-slim` and `postgres:18`, and a PyPI mirror that holds every package of `requirements.txt` at its exact version, and `setuptools` and `wheel` (pyVmomi is built from its source). Press Enter to keep the public one:

```bash
cd /opt/it-factory
read -rp "PyPI mirror (simple index), or Enter for pypi.org: " PIP
read -rp "Image python:3.13-slim from your registry, or Enter for Docker Hub: " BASE
read -rp "Image postgres:18 from your registry, or Enter for Docker Hub: " PGI
[ -n "$PIP" ] && echo "PIP_INDEX_URL=$PIP" | sudo tee -a .env
[ -n "$BASE" ] && echo "BASE_IMAGE=$BASE" | sudo tee -a .env
[ -n "$PGI" ] && echo "POSTGRES_IMAGE=$PGI" | sudo tee -a .env
```

Then build and start:

```bash
cd /opt/it-factory
sudo docker compose up -d --build
```

The first time takes a few minutes. If it stops on `429 Too Many Requests`, take the same two images from Amazon: [Docker Hub refuses](#docker-hub-refuses-429-too-many-requests).

**Check:** wait 30 seconds, then:

```bash
sudo bash scripts/check.sh
```

Every line starts with `OK`, and the last one is `Everything is fine.` Then the moving address: Keepalived takes it only once IT Factory answers, which is why it is checked here and not in step 4 (2.4f):

```bash
sudo bash scripts/ha.sh status
```

**Check:** `Held by:` says `this server`, and the moving address answers `ping` from your PC. Then check that SELinux protects IT Factory:

```bash
sudo docker compose exec app cat /proc/1/attr/current
```

You see `container_t` in the line. If you see `spc_t` instead, do step 1.2, then `sudo docker compose up -d --force-recreate`.

**5.1 Tune Rocky Linux for IT Factory** (2.2). First see what would change; nothing is changed by `check`:

```bash
cd /opt/it-factory
sudo bash scripts/tune-rocky.sh check
```

Each line starts with `OK` or `CHANGE`. Then make the changes, restart Docker, and size the database from the memory of the server:

```bash
sudo bash scripts/tune-rocky.sh apply
sudo systemctl restart docker && sudo docker compose up -d
sudo bash scripts/tune-rocky.sh db
sudo docker compose up -d db && sudo docker compose restart db app
sudo bash scripts/tune-rocky.sh check
```

What `apply` changes, each file kept first in `/etc/it-factory/tuning-backup`:

| What | Value | Why |
|---|---|---|
| tuned profile `it-factory-vm` | `virtual-guest`, swappiness 10, transparent huge pages on request only, dirty pages written early | PostgreSQL and the containers keep their memory, writes come in small steps |
| `/etc/sysctl.d/90-it-factory-net.conf` | BBR with fq, UDP receive buffers 25 MB, longer queues (16,384 packets, 4,096 connections) | Syslog bursts of Flow logs are not lost; HTTPS stays fast |
| `/etc/udev/rules.d/60-it-factory-disks.rules` | No I/O scheduler on virtual disks | The CVM already orders the writes |
| `fstrim.timer` | Each week | Freed blocks go back to the Nutanix storage container |
| journald | 1 GB, 3 months at most | The system disk does not fill up |
| `/etc/docker/daemon.json` | `live-restore`, no userland proxy, logs rotated (10 MB × 5), 65,536 open files | Containers keep running while Docker restarts; published ports by NAT only, which keeps the address of each Prism Central for Flow logs |
| PostgreSQL (`db`) | A quarter of the memory for its buffers (8 GB at most), half as cache, 4 GB of WAL between checkpoints, lz4 WAL compression, costs for SSD | Kept with the data (`ALTER SYSTEM`), so a replica made from it has them too |

To put everything back as it was: `sudo bash scripts/tune-rocky.sh undo`, then `sudo systemctl restart docker && sudo docker compose up -d`.

## Step 6. Sign in for the first time

**Where:** the server, then your browser.

**6.1** Create the password of the emergency account. It is shown once: save it.

```bash
cd /opt/it-factory
sudo docker compose exec app python -m itfactory set-emergency-password
```

**6.2** Open `https://it-factory.myhomelab.local`. Accept the browser's warning: the certificate is self-signed until step 8. Sign in as `emergency`.

**6.3** Publish your certificate authorities, so that IT Factory trusts your servers: **Administration, Certificates, Publish a certificate**. Choose the file, **For: Certificate authority**, **Publish**. Do it once for the Root CA and once for the Sub CA.

To get the files, on each CA server:

```powershell
certutil -ca.cert my-ca.cer
```

**Check:** both CAs are listed under **Published certificates**.

## Step 7. Connect Active Directory

**Where:** a domain controller, then your browser.

**7.1** Create the service account and the two groups, in PowerShell:

```powershell
New-ADUser -Name svc-it-factory -SamAccountName svc-it-factory -UserPrincipalName svc-it-factory@myhomelab.local -AccountPassword (Read-Host -AsSecureString "Password") -Enabled $true -PasswordNeverExpires $true -CannotChangePassword $true
New-ADGroup -Name GG-ITFactory-Admins -GroupScope Global
New-ADGroup -Name GG-ITFactory-Users -GroupScope Global
Add-ADGroupMember GG-ITFactory-Admins jeremie.moreau
```

This account only reads the directory. It needs no other right.

**7.2** In IT Factory: **Administration, Directories, Add directory, Active Directory**.

| Field | Value |
|---|---|
| Directory name | `myhomelab.local` |
| Server 1 | `dc01.myhomelab.local` |
| Server 2 | `dc02.myhomelab.local` |
| Method | LDAPS, port 636 |
| Certificate of the CA | Leave empty: you published it in step 6 |
| Account | `svc-it-factory@myhomelab.local` |
| Password | The one you just chose |
| Search base, user name attribute | Leave empty |

Press **Test connection**. Four lines must be green. Then **Save directory**. From 2.5c, its servers come in **Environments** too, with their address and the category **Directory** ([step 36](#step-36-dns-namespaces-optional-23a)).

**7.3** **Groups and rights** opens. Find `GG-ITFactory-Admins`, choose **Admin**. Find `GG-ITFactory-Users`, choose **User**. Press **Save rights**.

**Check:** sign out, and sign in with your own account. You see **Administration** in the menu. Keep the emergency password in a safe place: you need it once more, to choose the maintenance admins ([step 35](#step-35-maintenance-admins-23a)).

### Step 7 with FreeIPA instead (lab)

The same, with FreeIPA as the directory. Do 6.3 with the IPA CA first: it is `/etc/ipa/ca.crt` on any enrolled machine.

**7.1** A system account that only reads, which never expires. On an IPA server:

```bash
ldapadd -x -H ldaps://ipa01.myhomelab.local -D "cn=Directory Manager" -W <<'EOF'
dn: uid=svc-it-factory,cn=sysaccounts,cn=etc,dc=myhomelab,dc=local
objectclass: account
objectclass: simplesecurityobject
uid: svc-it-factory
userPassword: CHOOSE-A-LONG-PASSWORD
passwordExpirationTime: 20380119031407Z
nsIdleTimeout: 0
EOF
```

Then the groups:

```bash
kinit admin
ipa group-add it-factory-admins --desc "IT Factory admins"
ipa group-add it-factory-users --desc "IT Factory users"
ipa group-add-member it-factory-admins --users=jeremie.moreau
```

**7.2** **Administration, Directories, Add directory, LDAP**:

| Field | Value |
|---|---|
| Directory name | `myhomelab.local` |
| Server 1, Server 2 | `ipa01.myhomelab.local`, `ipa02.myhomelab.local` |
| Method | LDAPS, port 636 |
| Account | `uid=svc-it-factory,cn=sysaccounts,cn=etc,dc=myhomelab,dc=local` |
| Password | The one in 7.1 |
| Search base | `cn=accounts,dc=myhomelab,dc=local` |
| User name attribute | Leave empty: it is `uid` |

**7.3** In **Groups and rights**: `it-factory-admins` **Admin**, `it-factory-users` **User**, and a managers group if you use critical projects.

**Check:** **Test connection** shows four green lines, then sign in with your IPA account.

## Step 8. Install your HTTPS certificate

**Where:** your browser, then the Windows PKI server.

IT Factory asks for its own certificate with its own tool.

1. In IT Factory, **Certificates, Request a certificate**. FQDN: `it-factory.myhomelab.local`. Press **Send request**.
2. **Administration, Certificates**: press **Download request (CSR)** and copy the file to the PKI server.
3. On the PKI server:
   ```powershell
   certreq -submit -attrib "CertificateTemplate:WebServer" it-factory.myhomelab.local.csr it-factory.myhomelab.local.cer
   ```
4. Back in **Administration, Certificates**: choose the `.cer` file, press **Issue certificate**.
5. In **Certificates**, open `it-factory.myhomelab.local`. Download **Server + Sub CA + Root CA** and **Private key**.
6. **Administration, General settings, My own certificate**: choose the two files, press **Save settings**.
7. Delete the two files from your PC.

**Check:** close the browser and open `https://it-factory.myhomelab.local` again. There is no warning any more, as long as the PC trusts your Root CA.

## Step 9. Back up every night

**Where:** the server.

```bash
sudo tee /etc/systemd/system/it-factory-backup.service >/dev/null <<'EOF'
[Unit]
Description=IT Factory backup
[Service]
Type=oneshot
ExecStart=/usr/bin/bash /opt/it-factory/scripts/backup.sh
EOF
sudo tee /etc/systemd/system/it-factory-backup.timer >/dev/null <<'EOF'
[Unit]
Description=IT Factory backup, every night
[Timer]
OnCalendar=*-*-* 02:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now it-factory-backup.timer
sudo systemctl start it-factory-backup.service
```

It keeps the last 14 copies in `/opt/it-factory/backups`. Copy that folder to another machine, such as your NAS, but **never next to the master key**.

**Check:** `sudo ls -l /opt/it-factory/backups` shows one file with today's date.

## Step 10. Add Authentik (optional)

**Where:** your browser. Publish the CA of Authentik first, as in step 6.3.

1. In IT Factory: **Administration, Directories, Add directory, SAML**. Name: `Authentik`. Keep this page open: it shows two addresses.
2. In Authentik: create an application with a **SAML provider**.

| Authentik | Value |
|---|---|
| ACS URL | The **return address** shown by IT Factory |
| Audience | The **audience** shown by IT Factory |
| Service provider binding | Post |
| Signing certificate | Choose one, and keep **Sign assertions** on |

3. In IT Factory: **Metadata address** is `https://authentik.myhomelab.local/application/saml/APPLICATION-SLUG/metadata/`. Press **Test connection**, then **Save directory**.
4. **Groups and rights** opens. Type the name of an Authentik group exactly, press **Add**, choose its right, and **Save rights**.

**Check:** sign out. The sign-in page has a button **Sign in with Authentik**, and it works.

## Step 11. Draw the dependency map (optional)

**Where:** your browser, as an admin: **Administration, Components, Add a component**.

Start from the bottom, because a component must exist before another one can depend on it:

1. **Your network.** Enter its name, its type, its FQDN and its IP addresses. **Type** opens a menu: point at a main type (Network, Compute, Clusters…) to see its types, or type a few letters to find one.
2. **DNS, then Active Directory.** For both, tick **Everything depends on it**: you do not have to link them one by one.
3. **Then go up:** nodes, clusters, Prism Centrals, Nutanix Central, NDB, applications. For each one, tick what **It depends on**, and choose **Stops without it** or **Works with limits**.

The clusters and applications you entered in Network are already in the list. Edit them to complete them.

**A Nutanix cluster, its CVMs and its nodes.** Faster: **New cluster** does all of this in one form ([Step 15](#step-15-new-cluster-optional)). By hand, in this order:

1. **The switches**, type `Switch`, each one depending on your network.
2. **The cluster**, type `AHV cluster`, with nothing else for now.
3. **Each node**, type `Node`. In **Part of**, choose the cluster. In **Network**, **Add a vswitch** for each one (`vs0`, `vs1`), with its bond and bond mode, and for each NIC the switch and the port, such as `Ethernet1/4`.
4. **Each CVM**, type `CVM`, part of the cluster, that depends on its node (**Stops without it**).
5. **Edit the cluster.** In **Redundancy**, **Add a group**, add its three CVMs, and choose **It needs at least 2**.

**The map by levels** (from 2.1). The **Dependency map** opens **By levels**: Nutanix Central at level 1 when there is one, the Prism Centrals by region at the next level, the vCenter of ESXi clusters between a Prism Central and its clusters, then the Prism Element clusters, the other components by type, and the switch fabrics at the bottom. Without Nutanix Central, the Prism Centrals are level 1. As many clusters show as the window allows; the others are under **+N more** (click it for the list). Click a Prism Central to see all its clusters and the fabrics they use; a cluster, to see its Prism Central, its vCenter, its CVMs and its fabric; a CVM, to see its node, each virtual switch with its cards, the port of each card, and what one switch down does. The crumbs at the top go back up; **Open its page** opens the component. To place things:

1. **Region of a Prism Central:** **Edit** it, **On the map by levels**, **Region**, such as `Paris · DC1`. The regions already typed are offered.
2. **The Prism Central of a cluster:** reading a Prism Central sets it on each of its clusters (Step 24). By hand: on the cluster's page, **Edit the cluster alone**, **Managed by the Prism Central**.
3. **The vCenter of an ESXi cluster:** same place, **Its hosts managed by the vCenter**. A cluster that depends on a vCenter is placed under it too.
4. **Nutanix Central:** a component of type **Nutanix Central** that depends on the Prism Central it runs on (**It depends on**). It shows above every Prism Central: a full line to the one it runs on, dashed lines to the ones it manages.

**Map**, **Tree**, **List** and **Start order** are still there (Start order: [step 34](#step-34-the-dependency-map-in-three-views)). A type in the **Others** row opens **Map** with only that type.

**Your own types:** **Administration, Component types**. **Add a type** under a main type, and choose its **icon on the map**. Renaming a type there renames it on every component; giving it the name of another type joins the two. A type in use cannot be deleted.

**Check:** open **Dependency map** and click your network. Everything that depends on it turns red. The nodes and CVMs of a cluster are one box: double-click it to see them. Click one switch: the nodes with a NIC on each switch are only **Limited**.

**The Components list** (from 2.5a) has one line for each cluster: **Show its 6 parts** opens its nodes and its CVMs, **Show the parts of clusters too** opens them all, and a search looks in the parts. A component opened from this page has **Back to Components**.

**The Components tree** (from 2.0b). **Components** and **Dependency map, Tree** show folders: a component sits in the folder of its type, and the nodes and CVMs of a cluster sit under their cluster (by type when there are several). Open one folder at a time, or **Open all**; a search opens the folders that hold a match. What is open stays open while you work. To change the folders: **Administration, Components, Tree, Arrange the folders**: add folders and subfolders (up to 4 levels), move them with the arrows, and type the component types each one holds (a type sits in one folder; a new type joins **Component types**). From 2.5e the tree is in two views, and the usual folders are: in **Management**, Prism Central, vCenter, NSX, NDB, Kubernetes management, Microsoft Hyper-V, Other clusters, Network, Storage, Services, Servers and Power; in **Application**, Databases (Oracle, Microsoft SQL Server, PostgreSQL, MySQL, MariaDB, MongoDB), Applications and Kubernetes applications ([step 51](#step-51-the-management-view-and-the-application-view-25e)). **Back to the usual folders** brings them back: press it once after the update when you had arranged your own. Everyone sees the same folders, each with only the components they may see.

**Look inside, step by step** (from 2.0c). On the map, click a component: next to **Focus**, the map proposes what is under it, by type: an AHV cluster **View its CVMs (4)** and **View its nodes (4)**, a CVM **View its node**, a node **View its network attachment (2 switches)**. Each step shows the path and what is under its last step only, unfolded: the cluster and its CVMs; then the cluster, one CVM and its node; then the node's switches, with each vswitch, its bond mode, and each card with its switch and port listed above the map. **Looking inside** names the path: click a step to go back there, or **Back to the whole map**. Switches, networks and firewalls stay at the bottom of the map, also when nothing shown uses them.

**Switch fabrics** (from 2.0d). Two switches or more that work as one, such as a top-of-rack pair, become one component of type **Switch fabric**. In **Administration, Components**, press **New switch fabric**:

1. Under **Found in the switch names**, IT Factory proposes the switches whose names differ only by their end (`ecx-r1r3-tor-sw1` and `ecx-r1r3-tor-sw2` give `ecx-r1r3-tor`). Click one to fill the name and tick its switches, or type a name and tick them yourself (two or more; a switch already in another fabric is greyed).
2. Choose **How they work together**: MLAG, vPC, VLT, Stack or Other.
3. **Create the fabric**.

**Edit** on a fabric (in the Tree, the List or on its page) opens the same editor: add or take out a switch, change the name or the mode, or **Delete the fabric** (its switches stay, on their own). On the map, the switches fold into the fabric's box, which says how and which switches; click it for **Unfold** and **View its switches (2)**. A node's **network attachment** shows the fabric with its switches, and each card says `(fabric ecx-r1r3-tor)`. The nodes keep each card on its own switch: click one switch, the nodes are still only **Limited**; click the fabric, they stop.

**Only direct links** (from 2.0b). With **All types**, the map does not draw a link when other links already lead there: the cluster to a node (through its CVM), the cluster to a switch (through its nodes). The status line says how many; **Show them** draws every link. What stops when a component fails is the same either way.

## Step 12. Teams, approvals and projects (optional)

**Where:** your browser, as an admin.

1. **Administration, Teams, Add a team.** Give it a name, add one or more groups of your directory, **Save team**. Everyone in those groups is in the team, and can sign in as a user even without `GG-ITFactory-Users`.
2. **In an account**, in **RBAC settings**, **Add a team**, and leave **Everyone else** on **Does not see it**. Others no longer see that account, even by searching.
3. **To protect a password**, choose **Copies it, after an approval** for the team, or for everyone. Choose who answers (Admins or a team) and the longest time it may stay open.
4. **Projects**: admins press **New project**. Users press **Ask for a project**; the request appears in **Approvals** for every admin. A project has a name, why (100 characters), an objective (500 characters, several lines), a start and an estimated due date, and links and files from the start.
5. **Managers**: create the group `GG-ITFactory-Managers` in Active Directory and put the managers in it. In **Administration, Groups and rights**, give it the right **Manager**. A manager who is also an admin stays in `GG-ITFactory-Admins` too.
6. **Critical projects**: a manager opens a project, **Mark as critical**, and gives its due date. The owner then uses **Ask to change the due date**; another manager answers in **Approvals**.

**Check:** sign in as a user of the team. The account is there, with **Ask for access** instead of the password. Ask, answer as an admin in **Approvals**, and the password opens until the time chosen.

**Check the managers:** sign in as a manager, open a project: **Mark as critical** is there. As an admin who is not in `GG-ITFactory-Managers`, it is not.

## Step 13. Scan a subnet (optional)

When you create a subnet, **Scan it now** is ticked: IT Factory pings every address and tries the usual ports, then shows what answered. On any subnet, **Network**, open it, **Scan now**.

Ping works without root rights: `docker-compose.yml` sets `net.ipv4.ping_group_range` for the IT Factory container only. Nothing is needed on the server. On Kubernetes, the Helm chart sets the same setting, which Kubernetes counts as safe.

**Check:** the subnet page shows **Last scan**, and the addresses that answered are orange: **In use, found by scan**.

**DNS servers and domain controllers** (from 2.5c). An address that answers as a DNS server (port 53) or as a domain controller (Kerberos on 88, with LDAP on 389 or 636) comes in **Environments** by itself, with its name, in the environment of the subnet. A line you delete does not come back.

**An address with no name** (from 2.0b): a gateway (VRRP, HSRP), switch administration, a router or firewall interface, BGP peering, a load balancer VIP, an anycast or service address, an out-of-band console. On the address, **What is this address?**, choose **A network address** and its kind: the name is then optional.

**A cluster FQDN on its CVMs** (from 2.0b): Nutanix often puts the cluster's FQDN in the DNS on every CVM (a DNS round-robin). A scan that reads that name on a CVM's address shows it as **Matches: cluster FQDN, DNS round-robin**, not as a wrong name.

**A wrong name on an address?** Correct it in **Network**, on the address, or in **Environments**, on the server. For an admin, the other one follows, as long as it has the same IP address and the old name.

**Network by VLAN** (from 2.1). **Network** opens on **Subnets by VLAN**: one line per VLAN with the names it has, its ranges and gateways and the clusters that use it; click it to see its subnets. Two ranges on one VLAN (two sites) are flagged. **Clusters, and its name there** says the name each cluster gives the subnet, such as `vortirgen (as app-prod)`; an admin removes a name with **×**. **Open all** and **Close all** for a long list; a search opens what matches.

**From Prism** (from 2.1, admins). Once a Prism Central is read (Step 24), **Compare with Prism** lists its VLAN subnets that Network lacks: **New** (it is added with its VLAN, its gateway, and its IPAM pool as an IPAM range of the cluster), **Adds a name** (the same network is in Network under another name: only the cluster and its name there are added), **VLAN only** (Prism has no addresses for it: the VLAN keeps its name, and shows as **No IP range yet**; **Forget this VLAN** removes it), **Check first** (Network has that range on another VLAN, or it overlaps another subnet: nothing is offered). VPC subnets are not offered. Nothing changes until you tick lines and press **Add**; Activity says **Subnets added from Prism**.

**VMs** (from 2.1). **Network, VMs**: choose a Nutanix cluster, then group its VMs by **Subnet**, **Project** or **Owner**, as Prism Central gave them at its last reading, with each VM's power, addresses, vCPU and memory. A VM with cards in two subnets shows under both. Users see the VMs of the clusters they may see.

**Many subnets at once:** **Administration, Network, Import from CSV**. Columns `name, cidr, gateway, vlan, environments, clusters`, commas or semicolons; **Download the sample** shows one. Every line is checked, a line with an error is never imported, and nothing is saved until you press **Import**.

## Step 14. Categories (optional)

**Where:** your browser, as an admin: **Administration, Categories**.

Categories sort the servers in Environments, the accounts in the Vault and, from 2.5c, the components. Each one sits under a main category, so that the menus stay short.

**Given by themselves** (from 2.5c), on the component and on its line in Environments:

| Component | Categories |
|---|---|
| Prism Central | Nutanix, Prism Central (2.6c) |
| AHV cluster and its CVMs; its nodes | Nutanix, AOS (2.6c), AHV; the nodes Nutanix, AHV |
| ESXi cluster on Nutanix and its CVMs; its nodes | Nutanix, AOS, ESXi; the nodes Nutanix, ESXi |
| Hyper-V cluster on Nutanix and its CVMs; its nodes | Nutanix, AOS, Hyper-V; the nodes Nutanix, Hyper-V |
| VMware cluster, ESXi host | ESXi |
| vCenter, NSX Manager | VMware |
| NDB (2.5e), Nutanix Central, Flow Security Central (2.6c) | Nutanix |
| A Kubernetes cluster of Nutanix Kubernetes Platform (2.5e) | Nutanix, NKP |
| DNS service; Directory | DNS; Directory |
| A VM made a component (from 2.5d) | VM (2.6c), and its system: Microsoft or Linux, and its version, such as Windows 2022 or Rocky Linux 9 |
| Every VM a reading brings (2.6c) | VM, on its page and on the map, before its system |

They come with the component, and at the first start of 2.5c for what is there already. On the page of a component, an admin takes one off with **×** or adds one with **Add a category**: its line in Environments follows. One you take off does not come back. Renamed here, it is given under its new name; deleted here, it is not given any more.

**The system of every VM** (from 2.5d) comes from Nutanix Guest Tools or VMware Tools at each reading, and shows as tags on the page of the VM and on the map. Type `windows 2012` or `rocky` in **Go to** to find them all. A VM without its tools has no tag; in vCenter, the system chosen when the VM was made is used then, and the page says `declared`. The tags stay in IT Factory: nothing is written in Prism Central or in vCenter.

1. Press **Add the usual ones**: Directory, DNS and Network under Infrastructure, Databases, Storage and Backup under Data, and so on. Or press **Add a main category**, then **Add a category**.
2. Wherever you add a category (a server in **Environments**, an account in the **Vault**, **Add to Environments** in a scan), a menu opens: point at a main category, then choose. Typing a few letters finds a category in all of them; an admin can create one there too. To take a category off a server in **Environments**, an admin clicks the × on it (from 2.0d); Activity says which categories were added or removed.
3. Renaming a category here renames it on every server, account and component. Giving it the name of another one joins the two. **Delete category** on a category in use (from 2.0d) takes it off its servers, accounts and components first (they stay, without it), after a second click that says how many; Activity says `Category deleted`, taken off how many. A component type in use still cannot be deleted: each component needs one.

**Check:** in **Environments**, add a category to a server with the menu. Rename that category in **Administration, Categories**: the server shows the new name.

## Step 15. New cluster (optional)

**Where:** your browser, as an admin: **Administration, Components, New cluster**. From 1.1.

Create the switches, the network and DNS first ([Step 11](#step-11-draw-the-dependency-map-optional)), and the subnets in **Network**: the form uses them.

1. **Platform and name.** Choose the platform, then the name of the cluster, the domain and the environment. The nodes are named from the cluster: `ahv-dr-n1`, `ahv-dr-cvm1`… For Kubernetes, choose the distribution, 1, 3 or 5 control-plane nodes, and the number of workers (0: the control plane runs the workloads too, like minikube).
2. **Nodes.** One row per node, one column per address. Type the first address of a column, then **Fill down**: one more for each row. Below, the network of each node: virtual switches (AHV, vSphere, Hyper-V), bridges (Proxmox) or bonds (Oracle, Kubernetes on bare metal), each with its NICs, the switch and the port of the first node. The ports of the other nodes follow. For Kubernetes, **The nodes run on** chooses the cluster their VMs run on instead.
3. **CVMs** (Nutanix only). One per node, with its CVM and backplane addresses.
4. **Cluster.** Its own addresses (virtual IP, data services IP, vCenter, SCAN, API server VIP, ingress…), and **Add an address for** to add others. The redundancy: how many CVMs, nodes or control-plane nodes it needs. What it depends on. For Kubernetes, the load balancer pool, the network plugin, and the pod and service networks.
5. **Check and create.** Everything that will be created, and the addresses taken in each subnet. Press **Create**.

| Platform | Each node | Its controller | The cluster |
|---|---|---|---|
| Nutanix AHV | AHV host, IPMI | CVM, backplane | Cluster virtual IP, data services IP; needs N − 1 of its CVMs |
| Nutanix on ESXi (2.0e) | ESXi host, IPMI | CVM, backplane | Cluster virtual IP, data services IP, vCenter; needs N − 1 of its CVMs |
| Nutanix on Hyper-V (2.0e) | Hyper-V host, IPMI | CVM, backplane | Cluster virtual IP, data services IP, cluster name (CNO); needs N − 1 of its CVMs |
| VMware vSphere | Management, vMotion, vSAN, iDRAC / iLO | | vCenter |
| Microsoft Hyper-V | Management, storage 1 and 2 (SMB), BMC | | Cluster name (CNO); needs a majority |
| Oracle RAC | Public, node VIP, private interconnect | | SCAN 1, 2 and 3 |
| Kubernetes | Node IP | | API server VIP, ingress (public IP), load balancer pool, pod and service networks; the control plane needs a majority (etcd) |
| Other (Proxmox…) | Management | | Cluster virtual IP |

**What the form refuses,** in red as you type, and again on the server when you press **Create**: an address used twice, already on a component, taken in a subnet, the network, broadcast or gateway address, in a DHCP or reserved range, or in the pool of another cluster; a switch port already used; a name already used; a pod or service network that overlaps a subnet. Nothing is created unless everything is right.

**What it creates:** the cluster and its nodes and controllers, as components, with their parts, the redundancy and what needs what. The addresses in a subnet are taken there, each saying what it is for, such as `Cluster virtual IP, ahv-dr`. The pool becomes an IPAM range of the cluster. With **Add the cluster in Environments**, the cluster gets one row in **Environments**, with the category you chose, and its nodes and controllers are listed when you select it, to link the accounts that work on each.

**From a CSV file:** in step 1, **Download the template for** your platform, change the names and addresses in Excel, then **Upload a CSV file**. Four columns, `item, name, for, value`, commas or semicolons; one line per setting, address, virtual switch (or bridge, or bond) and NIC:

```
item,name,for,value
setting,platform,,Nutanix AHV
setting,domain,,myhomelab.local
cluster,ahv-dr,Cluster virtual IP,192.168.1.110
node,ahv-dr-n1,AHV host,192.168.1.111
cvm,ahv-dr-cvm1,CVM,192.168.1.114
virtual switch,vs0,Management and CVM,Active-backup
nic,vs0,eth0,sw-leaf-a Ethernet1/30
```

The form opens on **Check and create**, filled. A line it cannot use is listed with its number and the reason; nothing is created before you press **Create**.

**An address taken under another name** (from 1.5a), such as a CVM address that a scan saved under the name of its node: the field says `Taken in … by …`, and a yellow box **Addresses taken under another name** lists it. Check the DNS first (`getent hosts` the address). If the address really is for the new component, press **Take it over** (or **Take all over**): the error goes, and at **Create** the address gets its new name and role in Network. **Activity** says `Address taken over`, with the old name. **Undo** cancels it before **Create**. An address on a component, a gateway, or one in a DHCP or reserved range is never taken over.

**Check:** the cluster's page lists its addresses with what each is for. In **Environments**, the cluster is one row, such as `3 nodes, 3 CVMs`; select it, then a node: **Part of ahv-dr…** goes back. Searching a node's address finds the cluster.

## Step 16. Phone codes (MFA) (optional)

**Where:** your browser, as an admin: **Administration, General settings, Sign-in**. From 1.2.

**Phone code (MFA)** has four choices. **Nobody** is the default: nothing changes until you choose another.

| Choice | What happens |
|---|---|
| Nobody | No code is asked, even of people who set one up. |
| Each person chooses | Anyone can turn it on for themselves: **Phone code**, under their name in the menu. |
| Admins | Admins must have one: they set it up at their next sign-in. Users may turn it on. |
| Everyone | Everyone sets one up at their next sign-in. |

**What people need:** any authenticator app. On a phone: Microsoft Authenticator (**+**, **Other account**), Okta Verify (**+**, **Other**), Google Authenticator, FreeOTP or Aegis. Without a phone: KeePassXC or Bitwarden on the PC. The app reads the picture on the screen and computes the 6 digits by itself: it never talks to IT Factory, and IT Factory needs no Internet. When a code is set up, IT Factory shows 10 **recovery codes**, once: each works one time instead of a code.

**What the server needs:** the right time, within 30 seconds. On Rocky Linux:

```bash
sudo timedatectl set-ntp true
timedatectl | grep -i synchronized
```

**Expected:** `System clock synchronized: yes`. To take the time from the domain controllers, add `server adds01.emeagso2026.local iburst` and `server adds02.emeagso2026.local iburst` to `/etc/chrony.conf`, then `sudo systemctl restart chronyd`.

**A clock that is off (2.5g):** when a code is refused because the phone and the server do not agree on the time, the message says by how much and on which side ("Your phone is about 2 minutes ahead of the server of IT Factory"), and **Activity** keeps the same words. `sudo bash scripts/check.sh` checks the clock of the server too: it reports a problem when the server is not synchronized, or more than 5 seconds off.

**Lost phone:** the person uses a recovery code, or an admin opens **Administration, Logs and monitoring** and presses **Reset** next to the person's phone code. They set up a new one at their next sign-in when one is required.

**Not asked:** the emergency account (it must work when all else fails; each use is shown in red in Logs and monitoring, and sent to syslog), and sign-ins through Authentik or another provider: the provider asks for its own second step.

## Step 17. Logs and monitoring (optional)

**Where:** your browser, as an admin: **Administration, Logs and monitoring**. From 1.2. The page shows the sign-ins of the last 24 hours or 7 days, the last sign-in of each person (when, from which address, how), who is signed in now, and the names paused after wrong passwords.

### Syslog

1. Tick **Send the activity to a syslog server**, type the server and the port. Keep **TLS (encrypted)** on port 6514 when the server is outside your network: with UDP or TCP, names and addresses cross in clear text, and the page says so.
2. Its certificate must be signed by a public CA, or by a CA in **Certificates** (your SUBCA2026 chain). If the server asks for a client certificate, tick **The server asks for a client certificate** and give the certificate and its key, as PEM.
3. **Facility** (`local0` by default) and **What to send**: everything in Activity, or the sign-ins only.
4. **Send a test message**, then look for `IT Factory test message` on the server. Then **Save**.

Each line is RFC 5424, such as:

```
<133>1 2026-12-12T21:04:03.665+01:00 it-factory.myhomelab.local it-factory - signin [it-factory@32473 who="jerem@myhomelab.local" ip="10.0.10.25" action="Signed in" target="myhomelab.local" detail="Admin, phone code"] Signed in: myhomelab.local by jerem@myhomelab.local from 10.0.10.25
```

A wrong password is a warning (severity 4), an emergency sign-in an alert (1), the rest a notice (5).

### Prometheus and Grafana, on Docker

1. In **Logs and monitoring**, tick **Publish the numbers for Prometheus**, then **Make a token**. Copy it: it is shown only once.
2. On the server, as root, in `/opt/it-factory`:

```bash
cd /opt/it-factory
sudo bash scripts/setup-monitoring.sh
```

It asks for the token, writes the settings in `/etc/it-factory/monitoring`, adds `monitoring` to `COMPOSE_PROFILES` in `.env`, and starts Prometheus and Grafana. Prometheus is only on the internal network `it-factory_monitoring` and reads IT Factory over HTTPS. Grafana answers on port 3000, over HTTPS, with a self-signed certificate at first (put one from your CA in `/etc/it-factory/monitoring/grafana.crt` and `grafana.key`).

3. Open `https://it-factory.myhomelab.local:3000`, user `admin`, password:

```bash
sudo cat /etc/it-factory/monitoring/grafana-admin.txt
```

The dashboard **IT Factory** is in the folder **IT Factory**. The images come from Docker Hub by default: to take them from your Harbor, set `PROMETHEUS_IMAGE` and `GRAFANA_IMAGE` in `.env`.

**Your own Prometheus and Grafana:** **Prometheus settings** and **Grafana dashboard** on the page give the scrape settings and the dashboard to import (**Dashboards, New, Import**).

### Prometheus and Grafana, on Kubernetes

With kube-prometheus-stack, after **Make a token**:

```bash
read -rsp "Token: " TOKEN; echo
kubectl -n it-factory create secret generic it-factory-metrics-token --from-literal=token="$TOKEN"
helm upgrade it-factory helm/it-factory -n it-factory --reuse-values --set monitoring.serviceMonitor.enabled=true --set monitoring.grafanaDashboard=true --set-string monitoring.serviceMonitor.labels.release=kube-prometheus-stack
```

**Check:** in Grafana, the dashboard **IT Factory**, with **Signed in** above 0 after your own sign-in.

**Servers and jobs** (2.3a). Logs and monitoring shows two more sections, read again every 30 seconds:

- **Servers:** for each IT Factory server, the CPU and memory of the whole host, the reads and writes of each disk, each container that reports (`it-factory-app`, `it-factory-flows`) and the database (reads and writes from `pg_stat_io`, connections, size), with the last hour drawn. Read every 10 seconds from inside the container, with no Docker socket; a server that has not written for 3 minutes is shown as not reporting.
- **Jobs:** scans, Prism readings, automation runs and tests, deployments, Create in Prism, exports to S3, updates and add-ons: queued, running, done and failed in the last 24 hours, with the last failure.

The same numbers are in `/metrics` (`itfactory_host_cpu_percent`, `itfactory_host_memory_bytes`, `itfactory_disk_iops`, `itfactory_container_cpu_percent`, `itfactory_db_io_per_second`, `itfactory_jobs`, `itfactory_job_failures_last_day`, `itfactory_tasks_lost_last_day`…) and in two new rows of the Grafana dashboard, **Servers** and **Jobs**: download it again from the page and import it over the old one. Suggested alerts: CPU above 85 % for 10 minutes, less than 10 % memory available, `time() - itfactory_job_last_failure_timestamp_seconds < 3600`.

## Step 18. Ways in, and New cluster from a scan (optional)

**Ways in:** in **Components**, **Edit** a component, **Ways in**: its web page, SSH, RDP, VNC, Telnet, or any other link (`spice://`…). Everyone who sees the component gets the buttons, on its page and in **Environments**: a web page opens in a new tab, SSH opens your SSH program with the command to copy, RDP downloads a small `.rdp` file. When the last scan found such ports open, the page offers **Add them as ways in**. No password is kept in a way in.

**User name and Password next to Open** (from 2.1). When the vault has an account linked to the component's row in **Environments** (its FQDN or address), a web page, SSH or RDP way in shows **User name** and **Password**: they copy the account's name (such as `jeremie.moreau@emeagso2026.local` for Prism) and its password, to paste in the sign-in page that opened. With several accounts, a list chooses which. The password comes through the vault: who may see it, approvals, **Password copied** in Activity; it leaves the clipboard after 30 seconds. A browser cannot fill in another site's sign-in form, so nothing is typed for you; for no typing at all, use single sign-on on Prism and vCenter.

**New cluster from a scan:** in **Network**, open the subnet, then **Make a cluster from this scan**. Choose the platform, type a name or a range in **Show only** (clusters often share a subnet), then **Guess from the names** and check each row: virtual IP, node, CVM, IPMI… Addresses already on a component are not shown. **Open in New cluster** fills the form. An address taken in the subnet for the same name (by a scan, for example) is taken over by the new node.

## Step 19. The sign-in page (optional)

**Where:** your browser, as an admin: **Administration, General settings, Sign-in page**. From 1.3.

1. **Left side:** keep **The usual characters**, or choose **My picture** and a file: PNG, JPEG or WebP, up to 2 MB, at most 8000 pixels on each side. The picture fills the left side and is cropped to fit the window: make it upright, about **1200 × 1600 pixels** (3 to 4), with what matters in the middle third (wide windows cut the sides, narrow ones the top and bottom).
2. **Logo** (optional): shown above the title, **at most 260 × 64 pixels**, shrunk to fit. Make it wide, about 4 to 1, such as **520 × 128 pixels** (twice the size, for sharp screens), on a transparent background with no margin around it. A square logo shows at 64 × 64 only; a whole design board with its background shows tiny. PNG, JPEG or WebP, up to 300 KB.
3. **Welcome text** (optional): under the title, such as `Lab vault. Sign in with your lab account.` From 2.5c, a new install starts with a welcome text and a notice: it is a beta, for authorized people, and what they do is recorded. Change them, or bring them back with **Use the default texts**.
4. **Notice** (optional), such as `Authorized use only. Everything you do here is recorded.` Tick **People must accept the notice before they sign in** if your rules ask for it. From 2.5d, each person accepts it **once**: the password first, then a page with the notice, **I have read and accept it**, and IT Factory opens. It comes back only when you change its text. It is the same through Authentik or another provider, and for the emergency account. IT Factory keeps who accepted which text, and when; **Activity** says `Notice accepted`, and this page says how many people did.
5. **Preview** shows the page as you type. Press **Save settings**.

The pictures are checked on the server too: IT Factory reads their first bytes, not their name, refuses SVG (a drawing that can hold a script), and removes what a photo says about where and when it was taken. They are kept in the database, so backups, moves and copies take them along, and served at `/look/pic` and `/look/logo` by IT Factory itself.

## Step 20. VPCs and overlay (optional)

**Where:** your browser, as an admin: **Administration, VPCs and overlay**. From 1.3.

1. **Underlay:** the TEP (VTEP) pool of the hosts, such as `10.50.0.0/24`, the MTU (9000), the number of hosts with a TEP, the AS number of the switches, the top-of-rack pair (two switches of the map), and the prefixes kept out of BGP, such as the stretched `10.100.10.0/24`. **Save the underlay**.
2. **External networks**, on the same page: **Add an external network** for each network the VPCs reach the outside through, such as `ext-routed`, `172.16.100.0/24`, VLAN 100, routed (untick **Behind NAT**), and `ext-nat`, `192.168.50.0/24`, VLAN 50, behind NAT.
3. **VPCs, Add a VPC:** name, platform (Nutanix Flow Virtual Networking, or VMware NSX with its Tier-0 gateway), routing (**NAT** with floating IPs, or **No-NAT** with BGP), the external network, the overlay subnets, then the BGP gateways and peers (No-NAT) or the floating IPs (NAT). **Path to the switches** shows the way out, down to the top-of-rack pair.
4. **Checks:** what often breaks an overlay: MTU, size of the TEP pool, the same range announced twice, a stretched subnet announced by both sites, a routed VPC with a single BGP gateway, floating IPs outside their network.
5. **From Prism Central, nothing to import:** the VPCs of each Prism Central that IT Factory reads come by themselves, with their overlay subnets, their floating IPs and their external networks ([step 24](#step-24-versions-from-prism-optional)). A floating IP that goes to another VM in Prism shows in **VPCs, From Prism**: tick it to change it here. From 2.5e, an NSX Manager that IT Factory reads brings its Tier-1 gateways and its segments the same way ([step 51](#step-51-the-management-view-and-the-application-view-25e), 51.6), and the list is **From Prism and NSX**. **Import** is for one that IT Factory cannot reach: paste the answers of NSX Manager (`GET /policy/api/v1/infra/tier-1s` and `/infra/segments`), or of Prism Central (`GET /api/networking/v4.0/config/vpcs`, `/subnets`, `/floating-ips`), together, as JSON, then **Read it** and **Import**. VPCs already here, by name, are kept as they are.
6. **VPC traffic** (from 2.1): **Network, VPC traffic** draws how traffic goes through a VPC, from what this page holds: north-south (**VM to outside**, **Outside to a VM**) and east-west (**VM to VM, same VPC**, **VPC to VPC**), each step with the addresses it uses (SNAT and floating IPs for NAT; BGP gateways and kept addresses for No NAT), and a table of the differences. Users see it too, read only; untick **Users see VPC traffic in Network** to keep it for admins.

## Step 21. Licences (optional)

**Where:** your browser, as an admin: **Administration, Licences**. From 1.4. Users do not see this page.

1. **Windows:** put each Windows server in the category of its edition, in **Environments**: `w2k22ServerStd`, `w2k22ServerDc`, `w2k25ServerStd` or `w2k25ServerDc`. Then **Licences, Add a licence**, the product (for example **Windows Server 2022 Standard**), the serial number, the quantity bought (optional), the end date and the renewal contact. The licence covers every server of the category, now and later.
2. **VMware:** put the vCenter in **Components** with the type **vCenter**, and make the VMware clusters depend on it (a cluster made with **New cluster** and its vCenter address is found too). **VMware vCenter Server**: choose the vCenter. **VMware vSphere ESXi**: choose the vCenter, then tick its clusters.
3. **Nutanix:** **Nutanix Cloud Infrastructure**, choose the Prism Central, then the licence file (up to 1 MB). It is kept encrypted; **Download** gives it back.
4. **End date:** typed as MM/DD/YYYY or picked in the calendar, or **No end date**. **Renewal contact:** a name or an email at least; **Write to …** opens an email with the subject filled in.
5. **What needs you**, at the top: licences ended or ending within 90 days, more servers than bought, and servers, vCenters, VMware clusters and Prism Centrals with no licence.
6. **Products, Add a product** for anything else, such as Veeam attached to the components of type Backup, with a serial number, a file or both. A product with licences cannot be deleted.

Changing a licence without typing a serial number keeps the one it has: the list shows only its last 5 characters.

## Step 22. Cluster booking (optional)

**Where:** your browser, as an admin: **Requests, Cluster booking**. From 1.5. Everyone signed in sees this page.

1. Each cluster to lend must be in **Components** with the type **AHV cluster**.
2. **Cluster booking, Clusters:** tick **Can be booked** for each cluster people may ask for, and say in a few words what it is, such as `4 nodes, 128 cores, 2 TB of memory`. Change the longest booking (30 days) and the list of what people can deploy if you need to. Changes are saved as you type.
3. **Book a cluster:** one or two clusters, a start and an end date, what will be deployed, the whole cluster or part of it, the network, replication between the two clusters, clean or keep at the end, and why.
4. When no other booking has these clusters on these dates, the booking is made at once. When the dates cross another booking, the form says which one, **Find the next free dates** moves the dates, and **Ask an admin** sends it: it waits in **To answer**.
5. **To answer:** another admin, never the one who asked, opens the booking and presses **Approve** (both bookings then share the cluster) or writes a reason and presses **Refuse**. The person sees the answer and the reason.
6. The person who booked can **Cancel the booking** before it starts, or **Give the clusters back now** while using them. An admin can cancel any booking that has not started.

Every booking, answer, cancellation and change of the settings is written in **Activity**. The justification, the network details, the reason of a refusal and the names are encrypted in the database.

From 2.2, people also book clusters that IT Factory deploys for them, in the tab **Clusters to deploy**: see [step 33](#step-33-clusters-to-deploy-optional).

## Step 23. IT demands (optional)

**Where:** your browser, as an admin: **Administration, IT demand forms**. From 1.9. Everyone signed in sees **IT demands** in the menu, in **Requests**.

1. **If a manager approves first** (the usual choice): in **Groups and rights**, give the **Manager** right to the group of your managers. Without it, a form that asks for approval cannot be published, so that no demand waits forever.
2. **The team that answers:** in **Teams**, make the team, such as `Network team` with the group of your network engineers. Without a team, the admins answer.
3. **IT demand forms:** start from an example (**New subnet**, **Firewall opening**, **DNS record**, **Deploy a solution**, **New virtual machine**, **Service account**) or from **New form**.
4. **Fields:** drag elements onto the form, or click them: short and long text, number, date, list, several choices, yes or no, table, heading, help text; and **Lists from IT Factory** (environments, AHV clusters, subnets, components of a type, projects, teams, servers). Click a field to set it: **Look** (label, help), **Values** (the choices, or which IT Factory data; for a list, **People can type a new choice**), **Rules** (needed, smallest and largest, a pattern, **Show when** another field has a value).
5. **Who can ask:** everyone, some teams, or admins only. **Approval and team:** a manager first or not, the team that answers, the category in IT demands, the expected time. **Automation (planned)** says what comes after 1.9.
6. **Preview**, then **Publish in IT demands**. Later changes stay a draft until you publish again: people always fill the published copy. **Hide from IT demands** stops new demands; demands already sent go on.
7. **New choices people typed** appear at the top of the page: **Keep it** adds the choice to the list of its form, for everyone.

People choose a form in **IT demands, Forms**, fill it, and **Send the demand**. A manager, never the one who asked, approves or refuses with a reason in **To approve**; the team takes it in **To answer**, writes to the person, and marks it **done** with what was done, or refuses with a reason. The person follows it in **My demands**. Every step and every message is written in **Activity**; the answers, the reasons and the messages are encrypted in the database.

## Step 24. Versions from Prism (optional)

**Where:** your browser, as an admin, and Prism. From 1.9.

1. **In Prism Central** (or the Prism Element of a cluster without Prism Central): make a local user, or use a directory user, with the role **Viewer**. IT Factory only reads: it never changes anything and never starts an LCM inventory.
2. **In IT Factory, the vault:** add that account, such as `svc-prism-ro`, with its password, **without approval** (IT Factory reads Prism by itself, at night too).
3. **Components:** open the Prism Central (type **Prism Central**) or the AHV cluster, **Edit**, section **Versions from Prism**: the address (such as `https://pc01.emeagso2026.local:9440`), the account, **Read again at each automatic scan**, then **Save and read now**. From 2.5a, **Add a component** has the same section for a Prism Central, a vCenter and NDB: choose the account, and it is read when you press **Save component**.
4. IT Factory reads, with the v4 API of Prism Central: AOS and NCC of each cluster, Prism Central itself, AHV of each node, and what LCM found (Foundation, Files, Objects, NKP, firmware) with the versions LCM can upgrade to. A Prism Element alone answers the older v2.0 API: AOS, NCC and AHV. Components are matched by name or address: the clusters, their nodes and their CVMs. From 2.6c, **every software that LCM lists** comes too, by its name in LCM, for the Prism Central (such as MSP, FSM, Flow Network Security PC) and for each cluster (such as Cluster Maintenance Utilities, Flow Network Security). One that LCM no longer lists goes at the next reading, and Activity says `… gone from LCM`; one you typed by hand stays. When LCM does not answer, nothing goes.

**What a Prism Central gives by itself** (2.6c). Its **environment** goes to its clusters that have none, with their nodes and CVMs, at each reading and as soon as you change it on the Prism Central (Activity: `Environment given`). An environment you type on a cluster is its own: the Prism Central no longer changes it. Its **region** (**Edit**, **On the map by levels**) places on the map its clusters, their VMs, an NDB whose databases run on them, and the databases that NDB deployed.
5. Each version shows **from Prism** and the date on the component's page; an update LCM offers shows as **available in LCM**, and in the **Versions** column of Components. Firmware is listed on each node's page.

**Clusters, nodes and CVMs from Prism** (from 2.0b). In the same section, **Look for clusters, nodes and CVMs** reads, still with the Viewer account: each AHV cluster with its virtual IP, data services IP and FQDN; each node with its host name and its AHV, CVM and IPMI addresses; and from a Prism Central, each eth card of each node with its virtual switch (vs0, vs1…), the bond mode, and, when LLDP is on at the switches, the switch and the port it is plugged into. For each cluster IT Factory says **New**, the **changes** (missing nodes or CVMs, other addresses, another network) or **The same as in Components**, with notes: a card without LLDP keeps the switch and port you entered, a node that Prism no longer has is only noted. Each change goes through the checks of **New cluster** and **Edit the whole cluster**: IT Factory runs it and undoes it to show it, so a problem shows before anything changes. Tick the clusters and press **Add or change the clusters ticked**: Prism is read again and the clusters ticked are made or changed. A switch found by LLDP that is not in Components is added (type Switch, its management address); a card is kept only with its switch. New clusters get the usual ways in: Prism Element on the cluster name, SSH as `admin` and `nutanix` on the virtual IP (it lands on the Prism leader CVM); each CVM SSH as `admin` and `nutanix` on its address; each node SSH as `root` and its IPMI page. **Add what the readings find** does the same without you, for what is new only (below). Without it, the scan writes once in Activity what Prism has that Components has not. A Prism Element alone gives the nodes and CVMs, not their network.

**Add what the readings find** (from 2.5a, in the same section, on at first for a Prism Central you add). At each reading, by hand or at the automatic scan, IT Factory adds what it has not, with the versions and the VMs of each cluster at once:

| From Prism Central | Goes to |
|---|---|
| Its clusters, with their nodes and their CVMs | **Components**, in the environment of the Prism Central |
| The switches that LLDP gives | **Components**, type **Switch**. The nodes depend on them |
| Its VLAN subnets | **Network**, with the VLAN, the gateway and the IPAM pools. A range already there only gets the cluster and its name for it. A VLAN without addresses keeps its name |
| Its external networks, its VPCs, their overlay subnets and their floating IPs | **VPCs and overlay** |
| The addresses of its VMs | Taken in those subnets, under the name of each VM |

- Its VMs, storage containers, security policies, protection policies and recovery plans need nothing: each page shows them from the last reading.
- **Nothing is changed, nothing is removed.** What differs is only written in Activity.
- **What you delete in IT Factory stays deleted**: the next reading does not add it again. To take it back: **Look for clusters, nodes and CVMs**, or **Network, From Prism**.
- What cannot be added is said with its reason (`Not added: …`), once in Activity, and tried again at the next reading.
- **A cluster always comes in** (from 2.5c). An address inside an IPAM pool is no overlap: the cluster keeps it and the pool stays, and `Good to know: …` says it once, because Prism could still give that address to a new VM. A real clash is left out or renamed, and `To check: …` says it: an address or a name that another component has, the gateway of a subnet, a switch port given twice by LLDP.
- A cluster, a node and an ESXi host are known by the id that Prism or vCenter gives them (from 2.5c): renamed in IT Factory, they stay the same ones.
- **A subnet in Network is seen by every user.** To keep some for admins, turn the tick off before the first reading, and add them by hand in **From Prism**.
- **A Prism Central or a vCenter set before 2.5a** adds its clusters only, or nothing. From 2.5c, **Administration, Components** names them, with one button for all: **Turn it on and read now**, or **Leave them as they are**. It asks once.

**What runs on the clusters** (from 2.1). At each reading, a Prism Central is also asked, still with the Viewer role and only reading: the subnets (`GET /api/networking/v4.0/config/subnets`), the VMs (`/api/vmm/v4.0/ahv/config/vms` and `esxi/config/vms`), the user name of each owner (`/api/iam/v4.0/authn/users`), the project of each VM (`POST /api/nutanix/v3/vms/list`: a v3 list is asked by POST, it changes nothing), the storage containers and their usage, the volume groups with their disks and the iSCSI clients connected to them (`/api/volumes/v4.0/config/volume-groups`, `iscsi-clients`), and the statistics of each cluster for the last hour (`/api/clustermgmt/v4.0/stats/clusters/{id}`). Each part is read on its own: a Prism that refuses one (an older version, a missing licence) keeps the others, and what was read before stays. They show in **Network** (Step 13: From Prism, VMs) and on each cluster's page, **Capacity and storage**: CPU, memory and storage with what is used, the VMs and what they were given, the containers (size, used, copies, compression, deduplication, erasure coding) and the volume groups with who uses each one. The reading also records which Prism Central manages each cluster, for the map by levels (Step 11).

**Every object of every list** (from 2.5d). Prism Central gives its lists in pages of 100. A reading goes on until it has as many objects as Prism Central says there are, up to 20,000 in one list. When Prism Central answers that it has too many calls (429), the reading waits as long as it asks, then asks that page again. Before 2.5d, such an answer ended a list without a word, and a list stopped at 1,000 (5,000 for the VMs): objects were missing. **So read each Prism Central once after the update** (**Read now**).

The page of the Prism Central says what its last reading gave (**What the last reading gave**): `Every list is complete`, or in red the lists that are not, such as `VMs on AHV: 300 objects of 412`, and why. A list cut before its end never takes the place of the whole one read before.

| If a list says | Then |
|---|---|
| `300 objects of 412, then Prism Central answered 429` | **Read now** again later. If it comes back at each reading, something else asks that Prism Central a lot at the same time: move the automatic scan to another hour (**Network, Scans**) |
| `not given. Prism Central answered 403` | The account of the readings has no right on that part: give it the role **Viewer** on everything |
| `Prism Central counts 412, and gave 300 to this account`, or complete and an object is still missing here | The account does not see it. Check the projects and the access policies of that account in Prism Central |
| `3 VMs are on …, not in Components` | Add that cluster: **Look for clusters, nodes and CVMs**, or **Add what the readings find** |

**For the Dependency map** (from 2.2). Still with the Viewer role, and only reading: the categories (`GET /api/prism/v4.0/config/categories`), the protection policies (`/api/datapolicies/v4.0/config/protection-policies`), the VPCs (`/api/networking/v4.0/config/vpcs`) and, from 2.5a, their floating IPs (`/config/floating-ips`), and the protection domains of each Prism Element, asked to Prism Central, which passes the call on (`/PrismGateway/services/rest/v2.0/protection_domains?proxyClusterUuid=...`). From the VMs already read: each VM's categories, disks, host and the subnet of each card. Each VM's address goes in its subnet of Network under the VM's name, with the function `VM, from` and the name of the Prism Central: an address someone took by hand stays theirs, and an address whose VM is gone or moved is released at the next reading. The VPCs and their overlay subnets are offered in **VPCs and overlay**, **From Prism** ([Step 34](#step-34-the-dependency-map-in-three-views)). A Prism Central that refuses one of these keeps what was read before; the protection domains through Prism Central were checked against a stand-in, not a real Prism Central: if your Prism Central refuses to pass the call on, the Protection tab says **Not read yet** for its clusters.

**Nutanix on ESXi or Hyper-V** (from 2.0e). IT Factory reads the hypervisor of each host: a cluster whose hosts run ESXi becomes a **Nutanix ESXi cluster** (Hyper-V: **Nutanix Hyper-V cluster**), its hosts' addresses are **ESXi host**, and its nodes get the ESXi **Host client** (`https://<host>/ui`, as root), SSH as root and IPMI. Prism gives the virtual switches of AHV only, so the network of ESXi nodes (vSwitches, port groups, in vCenter) stays what you entered. A cluster made from Prism before 2.0e as an AHV cluster is corrected the next time you **Look for clusters, nodes and CVMs**: it shows **AHV cluster → Nutanix ESXi cluster (its hosts run ESXi)** and **Host addresses now ESXi host on …**; tick it and **Add or change**.

IT Factory must trust the certificate of Prism: if Prism has your own CA's certificate, publish that CA in **Certificates** (as for API forms). When the reading says the certificate is not signed by a trusted CA, press **Look at its certificates**: see [Step 26](#step-26-trust-the-ca-of-a-server-optional). Each reading, and each version that changed, is written in **Activity**; a reading that fails says why, on the component's page.

## Step 25. Change the address of IT Factory

**Where:** your browser, as an admin: **General settings, Name**. From 1.9.

1. Type the new name in **Address of IT Factory (FQDN)**, such as `it-factory.emeagso2026.local`, and press **Change the address**.
2. With a self-signed certificate, IT Factory makes a new one for the new name at once. With your own certificate, it is kept, with a warning when it does not cover the new name: replace it in **HTTPS certificate**.
3. Do what the green box lists, outside IT Factory: the DNS record (A and PTR), the return address in Authentik, and for Grafana `sudo bash scripts/setup-monitoring.sh` again (it reads the new name from IT Factory). Everyone signs in again at the new address.

The name is kept in the database and wins over `ITFACTORY_HOST` in `.env`, which is only the first name, given by `setup.sh`. To see it from the server: `sudo docker compose exec app python -m itfactory host`.

## Step 26. Trust the CA of a server (optional)

**Where:** your browser, as an admin: **Certificates**, section **Trust the CA of a server**. From 1.9a.

IT Factory calls some servers itself: Prism, API forms, the directories, syslog over TLS. It trusts the certificate authorities published in **Certificates**, and the public ones that come with it: the CAs of your lab must be published. When a call says *not signed by a trusted CA*:

1. Type the address of the server, such as `pc-anna.emeagso2026.local:9440` (or paste its `https://` address), and press **Look at its certificates**. From the Prism or vCenter section of a component, and from First start, **Look at its certificates** does it for you.
2. IT Factory lists what the server sends: its own certificate first, with its names, then the certificate authorities sent with it, each with who signed it, its end date and its **SHA-256 fingerprint**. It says whether it trusts the server now, and why not.
3. Compare the fingerprint with your PKI. On the PKI server or any machine with the file: `openssl x509 -in ROOTCA.cer -noout -fingerprint -sha256` (add `-inform der` if the file is binary).
4. Press **Publish as CA** on the certificate authority that matches. IT Factory checks the server again: it should say **IT Factory trusts …**. Activity says *Certificate published*, with where it was read and its fingerprint.
5. When the server does not send the root (most servers send their certificate and the subordinate CA only), the yellow box names it, such as `CN=ROOTCA`: publish it from your PKI with **Publish a certificate**, for **Certificate authority**. Publishing the subordinate CA alone is enough for IT Factory (for the directories too from 2.4f; until 2.4e they also needed the root), but publishing the root as well lets users download the full chain, and a database on your own PostgreSQL server needs it ([Migration 1](#migration-1-to-your-own-postgresql-server)).
6. **A vCenter** (from 2.5c) signs its certificate with a certificate authority of its own, and does not send it. IT Factory reads it on the vCenter itself (`https://<vCenter>/certs/download.zip`), keeps it only when it really signed the certificate, and shows it in a green box with its fingerprint: press **Trust it**.
7. When the server signed its own certificate (Prism's certificate after installation), there is nothing to publish: give it a certificate signed by your PKI (on Prism: **Settings, SSL Certificate, Replace certificate**), then publish your PKI's certificate authority.

Only admins can read a server or publish a certificate authority. Reading trusts nothing: nothing changes until you press **Publish as CA**. Addresses of the IT Factory server itself (127.0.0.1, link-local) are refused, as for every call.

## Step 27. Automation of IT demands (optional)

**Where:** your browser, as an admin: **IT demand forms**, a form, tab **Automation**. From 1.9b.

1. **An account for the automation.** In the vault, add an account such as `svc-automation`, **without approval** (IT Factory uses it by itself), with only the rights the actions need, such as a role in Prism Central that can create subnets (for a token, put the token as its password and choose **A token (Bearer)**).
2. **The certificate authority** of each system called must be published in **Certificates** ([Step 26](#step-26-trust-the-ca-of-a-server-optional) reads it for you).
3. Tick **Run actions for each demand of this form**, then for each step (up to five, run in order; the first that fails stops the others):
   - **What it calls:** an action of an API model (read from a Swagger file in **API forms**): each input is filled by a field of the form, a fixed value, a text with placeholders, or the vault password for a secret input; **Make form fields for the needed inputs not filled** adds them to the form. Or a call written by hand: method, path, headers, a JSON body; **Paste a curl command** fills them from Prism Central's API explorer or Postman (a password, an Authorization header or a cookie are never kept), and **Make form fields from the values of the body** turns each value into a field. A webhook is a call written by hand with **No sign-in**. From 2.2 there is no AWX step any more (AWX has had no release since July 2024): a form that still holds one shows it in red, as removed, and cannot be saved or published until it is changed; a demand sent with one before 2.2 never sends it, and its run stops there with the reason.
   - **Address:** `https://` and the host only, such as `https://pc-anna.emeagso2026.local:9440`. People's answers never change it.
   - **Placeholders:** `{{field}}` (the key of a field), `{{subnet.cidr}}`, `{{subnet.vlan}}`, `{{cluster.fqdn}}` for lists from IT Factory, `{{demand.num}}`, `{{demand.whoName}}`, `{{demand.uuid}}` (a new UUID for each call, for `NTNX-Request-Id`), and values kept by an earlier step, such as `{{s1.task}}` from `$.data.extId`. In a JSON body, text values go in quotes and numbers without.
4. **When it runs:** **The team presses Run** (after approval, a person of the team checks the demand first), or **By itself** once a manager approves (or as soon as it is sent, when nobody approves). Tick **Mark the demand done when every step succeeds** to finish it without the team.
5. Fill the form in **Preview**, then **Show the calls for the answers of the preview**: the calls as they would be sent. Nothing is sent. Then **Publish in IT demands**: publishing checks the accounts, the models and the needed inputs.

6. **Dry runs** (from 2.0b). Each step shows what it does: **reads**, **creates**, **changes**, **deletes** or **sends a message**, and **In a dry run** what happens to it: **Check with a GET** (the address is asked with GET, nothing changes), **Not sent**, or **Sent** (for a step that only reads). A step that needs a value from a step not sent is not sent either. **Test it** in the designer runs the form with the answers of the preview: **Dry run**, or **Run for real** (a second click confirms). A form that runs by itself and deletes or changes something shows a warning: test it first.
7. **A user name and password typed for one run** (from 2.0b), in **Test it** and on a demand: **Company ID** (`user@domain`, a directory account) or **Nutanix local account** (such as `admin`), for Prism Central's two sign-in pages. It is used for this run only: never saved, never in Activity, masked in what the run shows. On a demand, the team can make a **Dry run** before or after approval; it does not move the demand.

The manager sees what the automation will call before approving. The team sees each run: what was sent and what came back, encrypted in the database, the password masked. The person who asked sees the result of each step. **Activity** says `IT demand automation started`, `IT demand automation ran` or `IT demand automation failed`, with the account used.

## Step 28. Flow logs (optional)

From 2.2. Prism Central sends the hit logs of its Flow Network Security policies over syslog; the container `it-factory-flows` counts them, and VM traffic on the Dependency map comes from these totals (Prism Central has no API for its flows yet).

**Where:** IT Factory, **Maintenance, Add-ons**, then each Prism Central. The page needs the updater of the server, the one of [Install updates from the browser](#install-updates-from-the-browser): if the page says it cannot do it yet, run on the server `cd /opt/it-factory` and `sudo bash scripts/install-updater.sh` (without a signing key yet, it still installs the updater, and says no key may sign updates yet).

**28.1 Turn the receiver on.** In **Maintenance, Add-ons** (**Administration, Add-ons** in 2.2), **Flow logs**, click **Turn on**. The updater runs `scripts/setup-flows.sh` on the server, and the page shows what it prints. The receiver listens on port 5514, TCP and UDP, on the address of the server; the page shows that address.

**28.2 Tell it which Prism Centrals to read.** Under **Take lines only from**, tick each Prism Central of Components. A Prism Central of three VMs sends from each VM: give the addresses of its VMs under **Other addresses** when Components has only its virtual IP. **Save**. Lines from any other address are dropped and counted: Docker publishes the port past firewalld, so this list is the check. The receiver reads the setting again each minute.

**28.3 In each Prism Central**, as an admin: **Prism Central Settings**, **Syslog Server**, **+ Configure Syslog Server**: server name `it-factory-flows`, the IP address shown on the page, port `5514`, transport **TCP**. Then **Data Sources**, **Edit**: tick **Security Policy Hitlogs**, level **Informational**, **Save**. Prism Central also offers UDP and RELP; none has TLS, so the lines stay inside the lab. Then turn on the **policy hit logs** of each security policy; an AppType with no policy gets one in **Monitor**: it blocks nothing and logs what it sees.

**Check:** after two minutes, click **Read again** under **Health**. The page shows the last minute: lines a second, lines not understood, lines from other addresses, and each Prism Central with its last line. On the server, `sudo bash scripts/check.sh` shows `OK      Flow logs: the receiver counts`.

What is kept: totals by hour and pair of addresses, port, protocol, action and policy, 14 days (**Detail per VM**, 1 to 31), and by day, 90 days (**Totals per day**, 7 to 400). Never the lines. A line it cannot read is counted, and the last five, cut to 300 characters, are shown under **The last lines not understood** until the next minute, to fix the reader. `/metrics` has `itfactory_flows_lines_total`, `itfactory_flows_unreadable_total`, `itfactory_flows_dropped_total` and `itfactory_flows_lines_per_second`. The totals are neither in backups nor in moves: they start again from the next hit logs. To turn it off: **Turn off** on the same page.

**On the server instead** (the page shows the same): `cd /opt/it-factory`, then `sudo bash scripts/setup-flows.sh` or `sudo bash scripts/setup-flows.sh off`. The list of Prism Centrals can also be given there:

```bash
read -rp "Addresses of your Prism Centrals, separated by spaces: " PCS
sudo docker compose exec app python -m itfactory flows-settings --allow $PCS
```

**Activity** says `Add-on asked`, then `Add-on turned on` or `Add-on not changed` with the last line the script printed, and `Flow logs changed` with what was saved.

**28.4 Who may send** (2.3a). Flow logs moved to **Maintenance, Add-ons**. Under **Take lines only from**:

- **Refused senders:** each address whose lines were dropped, with its count and its last line, and **Allow**: a Prism Central set up but not ticked shows here.
- **Keep in step with Components** (off by default): the senders are every Prism Central of Components, and only those, checked each minute. Admins then change who may send by changing Components.
- **Also drop them in the firewall of each server** (off by default): the list goes into the firewall of every IT Factory server whose Flow logs are on, in the chain `IT-FACTORY-FLOWS` of `DOCKER-USER` (where Docker looks first), through the updater; a service puts the rules back at each start. Turn it on once the list is right: a refused sender then never reaches the receiver, so it is no longer listed.

On the server, the same by hand: `sudo bash scripts/setup-flows.sh firewall`, and `sudo iptables -S IT-FACTORY-FLOWS` shows the rules.

## Step 29. ZTF for cluster deployment (optional)

From 2.2. Cluster booking can deploy a booked cluster with the Zero Touch Framework (ZTF 2.1.1). It runs in the container `it-factory-ztf`, next to IT Factory.

ZTF 2.1.1 cannot destroy a cluster (its Foundation Central resource has no delete): at the end of a booking, IT Factory destroys it from a CVM, for every method ([step 33](#step-33-clusters-to-deploy-optional)).

**Where:** IT Factory, **Maintenance, Add-ons**, **ZTF, for cluster deployment**, **Turn on**, with the updater as in step 28. The first time, the build needs GitHub and the image registries of ZTF's Dockerfile (Docker Hub and ghcr.io): the page says so, in yellow, until `ZTF_BASE_IMAGE` is set (below). The build takes 10 to 20 minutes; you can leave the page, and come back to see the end.

It builds ZTF from its tag `v2.1.1` (target `runtime` of its own Dockerfile), adds the job server of IT Factory, makes a token in `/etc/it-factory/addons/ztf.token`, and starts the container. The page then says `ZTF answers: ztf, version 2.1.1. No job running.` or close to it. ZTF is not turned off while one of its jobs runs.

**Without Internet:** build the image once on a machine that has it, keep it in Harbor, and give its address in `.env`:

```bash
git clone --depth 1 --branch v2.1.1 https://github.com/nutanixdev/zerotouch-framework.git
docker build --target runtime -t naboo.emeagso2026.local/it-factory/ztf:2.1.1 zerotouch-framework
docker push naboo.emeagso2026.local/it-factory/ztf:2.1.1
```

Then on the server: `echo 'ZTF_BASE_IMAGE=naboo.emeagso2026.local/it-factory/ztf:2.1.1' | sudo tee -a /opt/it-factory/.env`, and **Turn on** in the page. The page shows the image it is built from.

**On the server instead:** `cd /opt/it-factory`, then `sudo bash scripts/setup-ztf.sh` or `sudo bash scripts/setup-ztf.sh off`.

How it is protected: the container never gets the Docker socket and publishes no port. IT Factory gives it each job on the internal network `it-factory_addons`, with the token. The passwords of a run come with the job: `input.yml` only names them (`{var.ipmi_password}`), the job server writes them in a variables file in `/run/ztf`, which is memory, and deletes it when ZTF ends; the log shows them as `••••••`. A password written in the files themselves is refused. Each cluster keeps its ZTF state in the volume `it-factory_ztf_state`, so the destroy at the end of a booking finds what apply made. One job at a time per cluster; a job stops after 6 hours.

How the page turns an add-on on or off: IT Factory writes a request in the folder it shares with the updater, as for an update. The updater, root on the server, runs only the setup script of that add-on (`scripts/setup-flows.sh` or `scripts/setup-ztf.sh`, with `off` or nothing), never a command typed in the page, and stops it after 80 minutes. It shows IT Factory only `COMPOSE_PROFILES`, `FLOWS_ADDRESS`, `FLOWS_PORT`, `ZTF_IMAGE` and `ZTF_BASE_IMAGE` of `.env`, never a password.

**Check:** `sudo bash scripts/check.sh` shows `OK      ZTF: the job server answers`, `OK      ZTF has no access to Docker`, `OK      ZTF publishes no port` and `OK      the ZTF token is read only`. Turned off, the state volume stays: the clusters it made can still be destroyed after turning it on again.

## Step 30. Show IT Factory: the demo (optional)

From 2.2. Nothing to install. In IT Factory, under your name in the menu, click **Open the demo**. A new window opens with the same interface on a sample lab: two Nutanix clusters, a Prism Central, three subnets, four accounts, two demands, a booking. Your own data is not in it.

- **An admin** sees the admin view, Administration included. **See it as a user**, at the bottom right, switches to what a user sees; **See it as an admin** comes back.
- **A user** sees the user view only.
- **A change** (save, delete, turn on, approve) is shown but never sent: a yellow note says **Demo: this change is not saved**. **Show** on a password gives `demo-only-not-a-real-password`.
- If the window does not open, allow pop-ups for your IT Factory address in the browser.

To show IT Factory with no server (on a laptop, in a meeting), open `samples/it-factory-demo.html` in a browser, with a double-click from its folder: the same demo in one file. It opens on the admin view; **See it as a user** switches.

**For the developer:** the sample lab is made by `tests/make_demo.py`, on an empty test database like the tests (its name must contain `test`: everything in it is erased). After a change of the interface or the API, make it again, then build:

```bash
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
read -rp "Empty test database, such as postgresql://itfactory:itfactory@localhost:5432/itfactory_test: " TDB
TEST_DATABASE_URL="$TDB" python -m pytest -q -p no:cacheprovider tests/make_demo.py
cd frontend && npm run build
```

## Step 31. Ask for a subnet (optional)

From 2.2. People ask for a subnet in **IT demands** without knowing the VLAN or the range: they choose where it must work, and the team gives them a free subnet, already on the switches. IT Factory never computes a new range or VLAN.

**Where:** your browser, as an admin.

**31.1 Give each Prism Central its region.** People choose a region first, then its clusters. **Components**, a Prism Central, **Edit**, **On the map by levels**, **Region**, such as `Paris · DC1`. A cluster takes the region of the Prism Central that manages it (reading the Prism Central sets it; by hand: **Edit the cluster alone**, **Managed by the Prism Central**). Clusters with no region are under **Without a region**.

**31.2 Mark the free subnets.** **Administration, Network, Free subnets**. Tick the subnets ready to give and press **Mark as free**. A subnet with an address taken cannot be free, and nobody can take an address in a free subnet. **Look free** lists the subnets with no address taken, no VM in Prism and nothing that answered their last scan: check them, then **Mark as free**. **Free subnets left** counts them by environment, stretched or not, and size, with **Few left** at 3 or fewer.

For a one-site subnet, **Used on** (in **Edit**, in Network) says the clusters it reaches. Give it the environment it is for: a subnet with no environment fits every environment.

**31.3 Define the stretched subnets.** On a subnet, **Where it works**, tick **Stretched across sites (two to four)**, choose the region of each site and the clusters it reaches there (**Add a site** for a third or a fourth: a witness site, a cloud; each site in a region of its own), and how it is stretched: **Flow Virtual Networking layer-2 stretch** or **The VLAN on both fabrics**. IT Factory checks that each cluster is in the region of its site and, when VPCs and overlay has an underlay, that the range is among the prefixes kept out of BGP. A stretched subnet is never proposed for a one-site demand.

**31.4 Offer the form.** On the same page, **Ask for a subnet, in IT demands**: tick **Offer it to everyone**, keep **A manager approves first** (it needs a group with the Manager right), choose the team that answers, and **Save**.

**31.5 Create it in Prism (optional).** Without it, **Give** records the subnet in IT Factory only, and the team creates it in Prism by hand. With it, **Give** also creates the subnet on each cluster ticked, through the Prism Central of that cluster (v4 API, `POST /api/networking/v4.0/config/subnets`, then its task is followed).

1. In each Prism Central, a local or directory account with a role that may create subnets and read the clusters and the tasks, such as **Network Infra Admin**.
2. In the **Vault**, that account, **with no approval** (IT Factory opens it by itself): **New service account**, its name and password.
3. Each Prism Central has its address: **Components**, the Prism Central, **Versions from Prism**, its address (`https://pc-workload1.emeagso2026.local:9440`). Its certificate must be trusted: its CA is in **Certificates**, published.
4. **Administration, Network, Free subnets**, **Give it and create it in Prism**: choose the **Account**, type the **DNS servers** and the **Domain** given with the pool (optional), and **Save**.

IT Factory first looks for a subnet with the same VLAN on that cluster: if there is one, it creates nothing and says **Already there**. The password is never written on the demand, in Activity or in a log.

**What happens then:**

1. A person opens **IT demands**, **Forms**, **Ask for a subnet**: the environment, **On one site** or **Stretched across sites** (two sites, **Add a site** up to four), for each site a region and then its clusters, what it is for, about how many machines, cluster pool or fixed addresses, firewall openings and why. **Today** says how many free subnets fit what they ticked.
2. A manager approves.
3. The team opens the demand: **Subnet to give** lists the free subnets that fit, the smallest first (the right environment, stretched or not as asked, reaching every cluster chosen, room for the machines and a fifth more). **Choose another free subnet by hand** shows the others. The team names it, chooses who can take addresses in it (the person who asked, the team, or everyone), keeps **Create it in Prism on** ticked for the clusters asked (with step 31.5; a cluster that cannot be reached says why), checks the **Pool** for cluster-pool addresses, and presses **Give** (it says the clusters: `Give VLAN 612 and create it in Prism on anna, vortigern`).
4. The demand is done: the person sees the VLAN, the range and the gateway. In Network, the subnet is **Given**, with the demand's number. **Activity** says `Subnet given` and `IT demand done`. **In Prism**, on the demand, follows each cluster: **Waiting**, **Creating…**, then **Created**, **Already there** or **Not created** with Prism's reason; **Create in Prism again** tries the failed ones only. **Activity** says `Subnet created in Prism` (or `already in Prism`, `not created in Prism`) for each cluster.

When the subnet is not used any more, **Release** puts it back to free: only once no address is taken in it and Prism shows no VM in it.

**Check:** sign in as a user, ask for a subnet, approve it as a manager, then give it as the team: the subnet shows **Given** in **Free subnets**. With step 31.5: **In Prism** says **Created** for each cluster, and Prism Central lists the subnet on each cluster (**Network & Security, Subnets**).

## Step 32. AD passwords (optional)

From 2.2. **Where:** your browser, as an admin: **Administration**, **Directories**, **AD passwords**. Only with an Active Directory (step 7).

1. Tick what you want:
   - **Warn before the password ends**, and from how many days (14 by default). Everyone then sees a banner on every page, red in the last 3 days, with **Change it now** and **Remind me tomorrow**.
   - **Change an expired password at sign-in.** When AD says the password has expired or must be changed at next logon, the sign-in page asks for a new one instead of refusing. AD checks its own rules.
   - **My AD password, for everyone.** Under each person's name: the current password, the new one twice. The other sessions of that person are signed out.
2. Press **Save**, then **Check now**. It shows LDAPS, the password rules of the domain (length, complexity, history, ages) and its PDC.

A locked or disabled account is refused at sign-in with AD's reason. **Activity** says `AD password changed`, `AD password changed at sign-in`, `Sign-in: new password needed` or `Sign-in refused`. A typed password is never kept and never written in a log.

Not in this version: resetting an AD password through an IT demand, and the rotation of vault accounts in AD. They come later.

**Check:** in AD, tick **User must change password at next logon** on a test account, then sign in with it: IT Factory asks for a new password, then signs you in.

## Step 33. Clusters to deploy (optional)

From 2.2. People book a cluster that does not exist yet: a block of nodes and its addresses. An admin deploys it for them, then ends the booking: the cluster is re-imaged, destroyed or kept.

**Where:** your browser, as an admin; then the image server of the lab.

**33.1 The images.** Put the AOS package and the AHV ISO in a folder of a web server of the lab, served in https, such as `https://naboo.emeagso2026.local/nutanix/`. Next to each file, a `.sha256` file: Foundation Central then checks what it downloads. On that server:

```bash
read -rp "Folder of the images on the web server: " DIR
cd "$DIR" && for f in *.tar.gz *.iso; do sha256sum "$f" > "$f.sha256"; done && ls -l *.sha256
```

With a Foundation VM, upload the same two files into Foundation itself (its page, **AOS** and **Hypervisor**).

**33.2 The methods.** **Administration**, **Cluster deployment**, **Methods**:

- **Foundation VM:** its address, such as `http://foundation01.emeagso2026.local:8000`. Foundation 5.x has no https: the IPMI passwords cross the lab network in clear. Keep the Foundation VM on the VLAN of the IPMI.
- **Foundation Central on:** the Prism Central where Foundation Central is on. It needs its address of Prism (its page, **Versions from Prism**). **As:** a vault account that opens without approval and may use Foundation Central.
- **Images from:** the folder of 33.1.
- **ZTF registers each cluster to its Prism Central:** only with ZTF (step 29).

Press **Save**, then **Check before running**. IT Factory must reach: the Foundation VM on port 8000, Prism Central on 9440, the image server on 443, the IPMI of the nodes on 443, the new clusters on 9440 and their CVMs on 22.

**33.3 A cluster that can be booked.** **Add a cluster**, then:

- its name (small letters, digits and dashes), site, model, 3 or 4 nodes of one block, the block serial;
- AOS and AHV: their versions, and their file names as in 33.1;
- **How it is deployed**: Foundation VM, Foundation Central API or Zero Touch Framework;
- the subnet of the hosts and CVMs, in Network with its gateway. The ports of the nodes carry its VLAN untagged;
- the first address of the hosts, of the CVMs and of the IPMI (the next nodes take the next ones), the VIP and the DSIP;
- the password of admin: **A new one at each deployment** (recommended), or always one vault account;
- IPMI: the user, and the same vault account on every node, or one per node. A password typed there once becomes a sealed vault account: the IPMI user, for `IPMI of <node>` (`ipmi-<node>` until 2.6g). Tick **After deployment, give each node a new IPMI password** to change them through Redfish;
- DNS and NTP servers, the domain, and its Prism Central.

Press **Add it**. Its addresses are taken in Network under the names of its parts (`bk-paris-01-1`, `bk-paris-01-1-cvm`...), so nobody takes them.

With Foundation Central or ZTF, each node must first call home to Foundation Central: Foundation Central lists it, **Available**.

**33.4 Book, deploy, end.**

1. **A person:** **Cluster booking**, **Clusters to deploy**, **Book it**: the dates, what for, and why. It is never shared: dates that cross another booking of it are refused.
2. **An admin:** **Deploy it** on its card. Untick a node that does not answer (3 at least), press **Check before running**, then **Deploy**. Each step shows while it goes on: the imaging (60 to 90 minutes), Prism Element, admin changed from its default password, the data services IP, the new IPMI passwords, then the cluster in **Components** and **Environments**. The password of admin goes into the vault as `admin`, for `Prism Element <cluster>` (admins only) and into **My secrets** of the person who booked.
3. **At the end, an admin:** **End the booking** on its card:
   - **Re-image it** (type its name). With a Foundation VM, the nodes are imaged again through IPMI. With Foundation Central and ZTF, the cluster is first destroyed from its first CVM, then imaged again once its nodes are back in Foundation Central.
   - **Destroy the cluster** (type its name). On its first CVM, as `nutanix`: the VMs are turned off, then `cluster stop`, then `cluster destroy`.
   - **Keep it**: it stays in Components as a cluster of the lab, and is offered no more. Its password of admin changes.

   After a re-image or a destroy, the cluster leaves Components and the vault, and its addresses are held again for the next booking.

**Activity** says `Cluster deployment started`, `Cluster deployed` or `Cluster deployment failed`, `Cluster booking end started`, then `Cluster re-imaged`, `Cluster destroyed` or `Cluster kept`. No password is in a step, in Activity or in a log. The certificates of the BMCs and of each new Prism Element are self-signed: IT Factory keeps the one it sees first, and refuses another one later.

Not in this version:
- the passwords of `nutanix` on the CVMs and of `root` on AHV stay the default ones: change them by hand. To destroy a cluster, IT Factory uses the vault account `<cluster>-nutanix` if you made one, else the default password;
- a runner VM for ZTF over SSH: ZTF runs in the container only;
- registering the cluster with a Foundation VM or the Foundation Central API: register it by hand.

**Check:** the first time, follow it on a block you can re-image. These calls were tested against stand-ins of Foundation, Foundation Central, Prism Element, Redfish and a CVM, not against your nodes.

Deployment is finished. Go to Part 2.

---

## Step 35. Maintenance admins (2.3a)

**Where:** your browser, signed in as `emergency`.

2.3 adds a third view, **Maintenance** (teal), for the pages that change IT Factory itself: **Maintenance admins**, **Updates**, **Add-ons**, **Replication**, **Database**, **Maintenance mode**, and in 2.3b **Deployment and recovery**. They leave Administration: an admin who is not a maintenance admin sees none of them, and their addresses answer *This page is for maintenance admins*, written in Activity.

Maintenance admins are the members of one directory group, who give a phone code at each sign-in, and the local accounts: `emergency`, and named local accounts such as `jeremie@local`, each with its own phone code. Only a maintenance admin chooses the group: Groups and rights does not offer this right.

**35.1** Create the group in Active Directory, with yourself in it:

```powershell
New-ADGroup -Name "IT-Factory-Maintenance" -GroupScope Global -Path "OU=Groups,DC=myhomelab,DC=local"
Add-ADGroupMember -Identity "IT-Factory-Maintenance" -Members "jeremie.moreau"
```

**35.2** Sign in as `emergency` (**Use a local account** on the sign-in page). **Maintenance** in the menu, **Maintenance admins**: choose the directory, type `IT-Factory-Maintenance`, **Save**. From 2.5c, the groups of the directory that match show under the box while you type, and a name the directory does not know is refused.

**35.3** Add a named local account for yourself, for when the directory is down: **New named local account** `jeremie`, **Add it**. Its password is shown once: save it with the master key. At its first sign-in (`jeremie@local`, **Use a local account**) it sets up its phone code.

**Check:** sign out, and sign in with your own account and your phone code. **Maintenance** is in the menu; an admin outside the group does not see it.

## Step 36. DNS namespaces (optional, 2.3a)

**Where:** **Administration, DNS**.

A namespace is a domain and the DNS servers that know it. The scans of its subnets ask these servers for the names of the addresses that answer, and **Create in Prism** gives them, with the domain, to the AHV IPAM of the new subnet. A subnet in no namespace keeps the resolver of the IT Factory server. Only servers of the lab are taken: a public resolver is refused, so that no name of the lab is asked outside.

**36.1** **New namespace**: a name (`Lab`), the domain (`myhomelab.local`), the DNS servers (the FreeIPA server, or your domain controllers), **Test it**: each server must answer for the domain.

**36.2** **Add a subnet**, or **Add every subnet in no namespace**, then **Save**. A subnet is in one namespace at most.

**In Environments by themselves** (from 2.5c). At **Save**, each new DNS server gets a line in **Environments**: its name (the one Components or Network has, else its reverse name, else `dns-10-0-0-53`), its address, the category **DNS**, and the environment of its subnet (else the first one). The servers of an Active Directory or an LDAP get one with **Directory** when the directory is saved, and a scan adds the ones it finds ([step 13](#step-13-scan-a-subnet-optional)). A server that is both has one line with both. A line you delete, or a category you take off, does not come back. What was saved before 2.5c comes at its first start.

**Check:** scan one of its subnets (Network): the names come from these servers. Activity says `DNS namespaces changed`.

## Step 37. First start (2.3b)

**Where:** your browser, signed in as `emergency`, right after step 6.

The first admin finds **Administration, First start**: an assistant that stays until every needed step is done, then can be hidden (it stays in the menu, in **Settings**). Each step says what is there already (**Now:**) and opens the page that does it, so you can stop and come back:

| Step | Where | Needed |
|---|---|---|
| Certificate authorities of the lab | Certificates ([step 26](#step-26-trust-the-ca-of-a-server-optional)) | Yes |
| Name and HTTPS certificate | General settings ([step 8](#step-8-install-your-https-certificate)) | Yes |
| DNS namespaces | Administration, DNS ([step 36](#step-36-dns-namespaces-optional-23a)) | Yes |
| Directory and rights | Directories, then Groups and rights ([step 7](#step-7-connect-active-directory)) | Yes |
| Maintenance admins | Maintenance admins ([step 35](#step-35-maintenance-admins-23a)) | Yes |
| Prism Centrals | In the assistant: name (FQDN), region, a read-only account kept sealed in the vault, then **Read it, then add it**. It brings its clusters, nodes, CVMs, switches, subnets and VPCs ([step 24](#step-24-versions-from-prism-optional)) | Yes |
| vCenters | In the assistant: name and a read-only account, kept sealed in the vault, then **Read it, then add it** (from 2.5a; before, it was added without being read). It brings its clusters, ESXi hosts, switches and subnets ([step 43](#step-43-read-a-vcenter-24a)) | No |
| NDB (2.6c) | In the assistant: name, a read-only account of NDB, then **Read it, then add it**. It is read as **Components, Edit, NDB** does ([step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c)) | No |
| Nutanix Central (2.6c) | In the assistant: name and the Prism Central it runs on. On the map it needs that one, and the other Prism Centrals need it, with limits | No |
| Flow Security Central (2.6c) | In the assistant: name. In Components and Environments; IT Factory does not read it yet | No |
| NKP clusters (2.6c) | **Security, Add a Kubernetes cluster** ([step 46](#step-46-kubernetes-in-security-24c)), then [step 64](#step-64-the-clusters-of-nkp-27a) | No |
| Environments | **List them in Environments**: a row for each Prism Central and vCenter, so that their accounts open from there | Yes |
| Backups and copies | Maintenance, Replication ([step 9](#step-9-back-up-every-night), [Part 5](#part-5-replication-and-copies)) | Yes |
| Syslog and Flow logs | Logs and monitoring, Maintenance, Add-ons ([step 17](#step-17-logs-and-monitoring-optional), [step 28](#step-28-flow-logs-optional)) | No |

From 2.4f, the page a step opens shows a bar with the step and **Back to First start**, until you go back to the assistant.

From 2.5a, both forms have the tick **Add what the readings find**, on at first. The account is tried before anything is written: when it does not open, nothing is added. Then the assistant lists what came with it, such as `Added: anna, AHV cluster with 4 nodes and 4 CVMs`, and from 2.5c what to check and what is good to know ([step 24](#step-24-versions-from-prism-optional)). The first reading of a large Prism Central can take a few minutes.

**Check:** *Every needed step is done* at the top of the assistant.

## Step 38. Maintenance, Logs (2.3b)

**Where:** **Maintenance, Logs**, when something goes wrong.

**Make a zip of the logs**: this server or every server, for the last hour, 24 hours or 7 days. Inside: a summary of each server (version, `check.sh`, time, disks, memory, Docker, the certificate of the page), each container's state and log, the IT Factory services, Docker, Keepalived, the errors of the system, SELinux denials, network and firewall, the settings, the servers, updates, code and backups, replication and connections. Passwords, keys and tokens are masked in every line; the master key, private keys and the database are never read into it. The zip is readable by IT Factory only and kept a day; each download is written in Activity. The logs service has its own unit, so it answers while an update runs.

**When the page does not answer,** on the server (the zip goes in your home folder):

```bash
cd /opt/it-factory
sudo bash scripts/logs.sh --all --since 24h
```

## Step 39. The map, disaster recovery, NDB and the Business view (2.3c)

**Where:** Administration, then the main menu.

1. **Places and links** (Administration): **Make them from the Prism Central regions**, then add rooms, rows and racks, and the lines between sites and regions (kind, provider, bandwidth, latency, a pair key for redundant lines). **Where components are**: each component's place, and in a rack its unit. From 2.5a, **only machines go in a rack**: a node, a host, a switch, a firewall, a storage array, a UPS. A CVM is where its node is (“On anna-1”), a VM where its cluster is: both follow it. A cluster or a VM can still have a site or a room. CSV in and out for a big site.
2. **Dependency map** opens on **The whole company**: World, Region, Site (Logical or Physical), Rack, and **Focus** on any component or VM. From 2.5c, what has no place yet is in **Alien world**, the last region: press its name to open it. A component leaves it as soon as it, its cluster or its Prism Central has a place; nothing is saved for it. Users see their own VMs and their team's components; the rest is a locked box. From 2.5e, the switch **Management | Application** at the top of the map, and a user can open a cluster where they have VMs: it shows these VMs, and nothing else of it. From 2.5d: each Prism Central and vCenter is before the clusters it manages; the copies go from cluster to cluster; a cluster or a node in the middle has its VMs on its right (**Runs on it**), by AppType or as **Group by** says; a VM in the middle has its networks, VLANs and addresses in its box, and its systems and databases.
3. **Disaster recovery**, **Settings**: the vault account that writes recovery plans, categories and protection policies (in both Prism Centrals, opening without approval), and the first VLAN of the test subnets. From 2.5a, choose it once: IT operations and Disaster recovery use the same account when only one of them has it ([step 50](#step-50-it-operations-25a)). With no account at all, the page says it before the button, and keeps nothing. **Subnet pairs**: where each subnet recovers. Owners ask for a plan in the page; an admin approves, then IT Factory writes it. From 2.5c, what an admin asks follows the option of IT operations ([step 50](#step-50-it-operations-25a), 50.2): written at once, or approved by another admin, as the environment of its VMs says. The number beside **Disaster recovery** in the menu says how many requests wait for an admin. IT Factory never removes anything in Prism Central.
4. **Storage** and **Backup and replication**: read from Prism Central at each reading; nothing to set. From 2.5d, **Storage** is by Prism Central, then cluster, then container, with the datastores of a vCenter; **List** puts all of them in one table, sorted by any column; a press on a container or a datastore opens the VMs that have a disk in it. From 2.5a, **Details** under a policy opens its VMs: the last copy of each one, its age when Prism Central was read, and the longest it may be. `1 missed` counts the VMs whose last copy was too old at that moment. **Read it again** asks Prism Central now.
5. **NDB**: a component of the type **Database service**, section **NDB (Nutanix Database Service)** (from 2.5a it shows on this type only, no more on a Prism Central or a cluster): its address, a read-only vault account, **Read at each automatic scan**, **Save and read now**. From 2.5d, its page lists each DB server with its VM (found by its id, else its address, else its name on that cluster), and each database with its name in NDB, its own name, the databases inside it and what it is a clone of. The page of the VM says its databases, and **Go to** finds a VM by the name of one. A DB server with no VM is first in the list: its VM is gone, or its cluster is not read here. From 2.5e, each database is a component, and the page of the NDB says how it is built ([step 51](#step-51-the-management-view-and-the-application-view-25e)).
6. **Business view**: in **Groups and rights**, give the right **Business** to the group of the business people. Alone, it gives the Business view only.

**Check:** the map shows your regions and sites; **Disaster recovery, Overview** lists your recovery plans from both Prism Centrals, each once.

**To confirm on your lab** (written from the API documents, not yet seen on real gear): the availability zone addresses of a v3 recovery plan (`https://<Prism Central uuid>`), the fields of microsegmentation policies and recovery points read in v4, the paths of NDB (`era/v0.9`).

## Step 40. The break-glass file (2.3c)

**Where:** **Maintenance, Break-glass export**, with your own maintenance account and its phone code (the emergency account cannot make it).

1. Tick the accounts that rebuild the lab, and **IT Factory master key**. Type the password of the file twice (14 characters or more), the emergency password if you want it in the file, and your phone code. **Make the file**: `it-factory-break-glass-<date>.html`.
2. Open it once, now, with its password: the accounts show. With a wrong password, nothing shows.
3. Copy it to two USB sticks, in two safes, **never next to the database backups**. Keep its password on paper, apart. Printed, the master key comes on a sheet of its own.
4. Each quarter, open it on a PC with no network (an empty VM). After you use it, change each password you used, and make a new file. The page and the Maintenance menu say when an account in it changed.

The file is made in memory and never kept on the server; the passwords typed are never kept or logged. Activity records who made it, when, and which accounts are in it.

## Step 41. Check what people paste (2.3c)

Nothing to set. Wherever people paste (the body of an automation step, a curl command, a VPC import, a Swagger file), IT Factory checks it as they type, and again when it is saved: JSON, YAML, cloud-init (with cloud-init's own schema, kept in `itfactory/data`), shell (`bash -n` and ShellCheck), Windows `autounattend.xml` and Kickstart. A password, a token or a private key in it is refused. **Check a file**, in the main menu for everybody (from 2.5a; before, it was in Administration), does the same for any file, such as the sample `deploy/cloud-init/it-factory-server.yaml`: its only error is its lab password in clear, `plain_text_passwd`.

**New form from a sample** (IT demand forms): a curl command, a JSON body or YAML becomes fields and one step; the preview must equal the sample; the draft opens in the editor. A secret of the sample is sent as `{{vault.password}}`, the password of the step's vault account.

## Step 42. Security (2.4a)

**Security**, in the group **Network and security** of the menu, shows the protections IT Factory reads, drawn around what you choose. In 2.4a the source is **Nutanix Flow**: the security policies of each Prism Central IT Factory reads ([step 24](#step-24-versions-from-prism-optional)), with every rule, its address groups and service groups, at each reading. Nothing is changed in Prism Central: a rule is changed there, and shows here at the next reading.

- **Map:** a VM, an application (AppType) or any category, or a subnet in the middle; who may reach it on the left, what it may reach on the right, each line with its ports, its policy and its rule, and the traffic Flow logs saw in 24 hours laid over it ([step 28](#step-28-flow-logs-optional)). **Anything else** says what happens to the rest: blocked (the policy is enforced), allowed for now (Monitor) or open (Allow all, or in no policy). **Go to** (`Ctrl K`), **Dark** and **Day**, **Seen traffic**, **Only what needs me**.
- **Protections:** every policy and its rules, and **Only what needs me**: VMs in no policy, policies left in Monitor, rules open to any address (in red on SSH, RDP, WinRM or Prism), outbound Allow all.
- **Sources and changes:** where IT Factory reads, the last reading (time and calls), what it found, **Read now**, and what changed between two readings (also in Activity: `Security rules changed`).

**Who sees what.** Admins see everything. A user sees the rules that touch their own VMs (owner in Prism Central, or a project named after their team); the far end that belongs to another team is a locked box: what it is and its team, never its name or address. To let a group see every rule without being admin, give it the right **Security** in **Administration, Groups and rights**: its members sign in as users, see all of Security with Sources and changes, and can Read now; they change nothing else.

**Check:** open **Security**: your VMs and applications are listed. Choose a VM: its lines show the ports and the policy; choose a line: **See the rules of** opens the policy in Protections.

| If | Then |
|---|---|
| Nothing read yet | No Prism Central is read: [step 24](#step-24-versions-from-prism-optional). The rules come with its next reading (Read now in Sources and changes, or in Components) |
| A VM is in no policy | Give it an application category and a policy in Prism Central. A VM covered only by the Monitor policy on `AppType: Unclassified` counts as in no policy |
| No traffic on the lines | Flow logs is off, or Prism Central does not send its hit logs to IT Factory: [step 28](#step-28-flow-logs-optional) |

## Step 43. Read a vCenter (2.4a)

IT Factory reads a vCenter 7 or 8 as it reads a Prism Central, with an account of the vault, only reading. Two APIs: the REST API for the inventory (clusters, hosts, networks, VMs, their cards, disks and guest addresses), and the Web Services API with pyVmomi for what REST does not give (the switches, port groups and their VLANs, each host's physical cards and the switch port it reaches by CDP or LLDP, the VMkernel adapters, the datastores of each cluster and so its storage: Nutanix (AOS), vSAN, external or local).

**1. In vCenter,** give the account the role **Read-only**, on the vCenter object at the top of the inventory, with **Propagate to children**. Put the account in the vault (Vault, New account, Approval off). CDP or LLDP must be on (listen) on the virtual switches for the switch ports to show.

**2. In IT Factory,** Administration, Components: the vCenter is a component of type **vCenter** (First start adds it). Open it, **Edit**, **Read this vCenter**: its address (`https://vcenter.emeagso2026.local`), the account, **Read again at each automatic scan**, then **Save and read now**.

**Add what the readings find** (from 2.5a, on at first for a vCenter you add): at each reading, its new clusters with their ESXi hosts, its ESXi hosts that are in no cluster, the switches that CDP or LLDP gives, and its port groups in **Network**. A port group becomes a subnet when IT Factory knows its range (from the VMkernel adapters of the hosts, and from VMware Tools in the VMs, when Tools gives the length of the prefix); otherwise only the name of its VLAN is kept. The rest is as for a Prism Central ([step 24](#step-24-versions-from-prism-optional)): nothing is changed or removed, and what you delete is not added again.

The version of vCenter, and the ESXi version of each host and each cluster, come with them (from 2.5a), marked **from vCenter**. A cluster works without its vCenter: the link between them says **works with limits**.

**3. Look for clusters** does it by hand: tick the clusters to add, **Add the ticked clusters**: each one becomes a VMware cluster with its ESXi hosts (their management, vMotion and vSAN addresses) and depends on the vCenter. From 2.5a, a cluster already in Components that misses some of its hosts is listed too, with the hosts to add. A Nutanix cluster on ESXi is left to its Prism Central (its Look for clusters adds it with its CVMs). At the next reading, the VMs of the clusters in Components show on their page, as AHV VMs do. From 2.5d, every VM comes with its network, its disks, its datastores and its system (before, the first 400 of each vCenter).

**4. Network, Port groups** (admins): every port group of every vCenter, matched to Network by its VLAN; a VLAN that Network does not have is marked.

This account only reads. From 2.5d, IT operations can also create and delete port groups, with another account: [step 50](#step-50-it-operations-25a), 50.6.

**Check:** after Save and read now, the lines say how many clusters, hosts, port groups and VMs were read; Activity says `vCenter read`.

| If it says | Then |
|---|---|
| `vCenter refused the user name or the password.` | The account's password in the vault, or the account is locked in vCenter |
| `This does not answer like vCenter 7 or 8 (/api/session)` | The address is not a vCenter 7 or later, or a proxy answers in its place |
| `Its certificate is not signed by a trusted CA` | From 2.5c, **Look at its certificates** beside it, then **Trust it**, then **Read now** ([step 26](#step-26-trust-the-ca-of-a-server-optional)). Before: publish the CA of vCenter (its VMCA root, or your sub CA) in Certificates |
| `pyVmomi is not installed here` | The update was built without `pyvmomi` in the PyPI mirror: add it (see the top of this guide), then install the update again. Until then, clusters, hosts and VMs are read, but not the switches, port groups, uplinks and storage kind |
| No switch port on the uplinks | CDP or LLDP is off on the virtual switch, or on the physical switch |

## Step 44. The vault key and the key shares (2.4b)

From 2.4b IT Factory has two keys. The **master key** opens names, Activity, settings, the directory and the phone codes: what sign-in and the inventory need. The **vault key** opens the vault: account passwords, SSH private keys, My secrets, and the passwords waiting in a rotation or a reset. A read-only server ([step 45](#step-45-a-read-only-server-24b)) needs the vault to have its own key: it gets the inventory and the vault apart, each into memory only.

**1. On the server that holds the moving address,** make the vault key, and give it to the other full servers (never to a read-only one):

```bash
cd /opt/it-factory
sudo bash scripts/vault-key.sh --send
sudo docker compose up -d --force-recreate app
```

With one server, `sudo bash scripts/vault-key.sh` without `--send`. On each other full server: `sudo docker compose up -d --force-recreate app`. Keep a copy of `/etc/it-factory/vault/vault.key` where the master key is kept.

**2. Maintenance, Keys.** It shows both keys by their key id, and each server with the vault key or not. Make a backup first (`sudo bash scripts/backup.sh`, then tick **I made a backup today**, or the backup of the last update counts), type your phone code, **Give the vault its own key**. Every vault value is sealed again in one transaction: all or nothing. Activity: `Vault given its own key`.

**3. The key shares.** **Make the shares**: name three holders, type your phone code. Each share is shown once, `ITF1-` then 15 groups of 4: give each holder their own, on paper or in their password manager, never two to the same person. Any two open both keys on a read-only server when the primary is gone. IT Factory keeps only a fingerprint of each; **Make new shares** when a holder leaves (the old ones stop working). The shares stay good after a change of either key.

**4. A new break-glass file** ([step 40](#step-40-the-break-glass-file-23c)): from now on it carries both keys. The Keys page says when the last file has the master key only.

**Check:** Maintenance, Keys shows **In use since** on the vault key, and `0` values still sealed with the master key. `sudo bash scripts/check.sh` says `only IT Factory and root can read the vault key`.

| If it says | Then |
|---|---|
| `This server has no vault key: run scripts/vault-key.sh on it first` | Step 1, then restart IT Factory on that server |
| `Every server must have the same vault key first: itf-2 has not` | `sudo bash scripts/vault-key.sh --send` on the server with the key, then restart IT Factory on itf-2 |
| `Every server must run 2.4b first` | Update the servers first ([Each new version](#each-new-version)) |
| `Make a backup first` | `sudo bash scripts/backup.sh`, then tick **I made a backup today** |
| `In this backup the vault has its own key` (restore) | Put the vault key of that backup in `/etc/it-factory/vault/vault.key` (from the break-glass file), restart IT Factory, then restore |

## Step 45. A read-only server (2.4b)

A read-only server is a full IT Factory on its own VM, on any subnet, even on another site, reached at its own name. Its database is a live copy of the primary, seconds behind. People sign in with their usual rights and read: the inventory, the network, the map, and the vault with its usual approvals. Every change is refused (it says to make it on the primary). It never holds the moving address and never becomes the primary.

Its passwords are protected in six layers (agreed 17 December): **no key on its disk** (no swap, no core dump); **two keys**; **opened from the primary** by a maintenance admin with a phone code, or **with two key shares** when the primary is gone; **the keeper**, a container with no network and no disk that holds the vault key and opens one value at a time for a named person (30 a person and 200 for the server in an hour, then the vault closes), each opening in the host journal; and **the same rules**: a password is shown only once this server's Activity and syslog took the line. In 2.4b it copies the built-in database of one or two servers; with three servers (Patroni) it comes once tried on the check cluster.

**1. Before:** the vault has its own key ([step 44](#step-44-the-vault-key-and-the-key-shares-24b)); syslog over TLS or TCP is set ([step 17](#step-17-logs-and-monitoring-optional)): without it the read-only server shows no password. A new VM: Rocky Linux 10, 4 vCPU, 16 GB, a second disk for /data, the account `sysadmin` with sudo and password sign-in on, a DNS name of its own (such as `mirror-1.emeagso2026.local`). The network lets through: from it to the primary, 5432 (the copy, over TLS) and 443 on the moving address (it asks for its keys, says its state); from people, 443; from the IT Factory servers, 22.

**2. Maintenance, Deployment and recovery, Add a read-only server:** its name, address, own name for people, site; **Connect and read its host key**, compare it on its console in Prism (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`), **It is the same: trust it**; the password of `sysadmin` there (typed once, never kept); tick **Let the primary open its inventory by itself after a restart** if you want it (never the vault). **Add it.** The updater checks the server (it turns swap and core dumps off), installs Docker, copies IT Factory with no key file, makes its certificate and its identity key, makes its account `ro_mirror_1` and slot on the primary (replication and reading only), copies the database, and starts it locked.

**3. Open it.** Its page says **mirror-1 is locked** with a fingerprint such as `7F3A 91C2 · 5D0E 44B8`. On the primary, Deployment and recovery shows **mirror-1 asks for its keys** with the same fingerprint: compare them, choose **The inventory** or **The inventory and the vault** (12 or 4 hours), type your phone code, **Open it**. Within a minute it opens. 30 minutes before the vault closes it asks again: the banner on the primary's pages says it, **Open it again**.

**4. When the primary is gone,** two holders type their shares on its locked page, each with their name: it opens both keys for 12 hours. A wrong share is named at once; each share typed goes to syslog (who and which one, never the share).

**5. Its certificate.** It starts with a certificate it made for its own name: browsers warn until you replace it. With a certificate of your CA for that name: put it in `/etc/it-factory/readonly/tls.crt` and its key in `tls.key` (owner 10001, mode 400), then `sudo docker compose up -d --force-recreate app` there.

**Check:** on the read-only server, `sudo bash scripts/check.sh` says `no key file on this server`, `no swap`, `core dumps off`, `its copy of the database follows the primary`, and the containers `app`, `db`, `localdb` and `keeper` run. Once open, its pages show the green banner **Read-only server mirror-1** with the vault's time left. In Grafana, `itfactory_readonly_vault_seconds_left{server="mirror-1"}`: alert below 1800 for 1 minute.

| If it says | Then |
|---|---|
| `Give the vault its own key first` | [Step 44](#step-44-the-vault-key-and-the-key-shares-24b) |
| `Syslog cannot take the line now, so this read-only server shows no password` | Logs and monitoring, Syslog, on the primary: TLS or TCP, then Send a test line |
| `Set up your phone code on the primary first` | People who never set up their phone code do it on the primary once |
| `The clocks of the two servers differ by more than 5 minutes` | chrony on the read-only server (`chronyc tracking`) |
| `30 passwords opened by you in the last hour` | The limit of a read-only server: wait, or use the primary |
| `The vault closed: 200 passwords were opened on this server in an hour` | A maintenance admin opens it again from the primary, after looking at why |
| mirror-1 stays locked, no ask on the primary | On it: `sudo docker compose logs --tail 50 app`; it reaches the primary's name on 443? its `/etc/it-factory/readonly/primary-ca.pem` is the primary's certificate? |

To remove it: Deployment and recovery, Read-only servers, **Remove**, type its name. Its account and slot go on the primary, the servers' key leaves it, its containers stop; the VM is not deleted and keeps no key.

## Step 46. Kubernetes in Security (2.4c)

From 2.4c, Security also reads Kubernetes clusters: namespaces, pods with their Deployments, StatefulSets and DaemonSets, services and NetworkPolicies. On each cluster it uses an account of its own that can only read. Calico, Cilium and AdminNetworkPolicies are counted, not drawn yet. Nothing changes on the cluster: a rule is changed there (`kubectl apply`), and shows here at the next reading (each scan slot, or **Read now**).

**Who:** admins and the people with the right **Security**. Pods have no owner in IT Factory, so users do not see them.

**In IT Factory:** **Security**, **Sources and changes**, **Add a Kubernetes cluster**:
- **Name**, such as `cka-lab`.
- **API address:** the `server:` of its kubeconfig, such as `https://cka-lab-api.emeagso2026.local:6443`. Every IT Factory server must reach it.
- **Its CA:** paste `certificate-authority-data` from its kubeconfig as it is, or choose a CA published in Certificates.

**1. Apply this YAML on the cluster, once.** On a PC with kubectl for that cluster (Git Bash on Windows), **Copy the YAML** on the page, then:

```bash
cat > itfactory-security-read.yaml
```

Paste, press Enter, then Ctrl+D. Then:

```bash
kubectl apply -f itfactory-security-read.yaml
kubectl auth can-i list secrets --as=system:serviceaccount:itfactory-read:itfactory-reader
```

It makes the ClusterRole `itfactory-security-read` (get, list and watch only; no Secrets, ConfigMaps or exec), its binding, the namespace `itfactory-read`, the ServiceAccount `itfactory-reader` and its token. `can-i list secrets` must answer `no`. From 2.4d the YAML also reads nodes, persistent volumes and their claims, storage classes, CSI drivers and the metrics of metrics-server, for the Dependency map ([step 49](#step-49-kubernetes-inside-the-dependency-map-24d)): on a cluster added in 2.4c, apply it again, then **Read now**. From 2.5e it also reads the clusters of Cluster API (`clusters.cluster.x-k8s.io`): IT Factory then knows which clusters a management cluster deployed, such as the one of NKP. Apply it again once on each cluster ([step 51](#step-51-the-management-view-and-the-application-view-25e), 51.7).

**2. Copy the token it makes:**

```bash
kubectl -n itfactory-read get secret itfactory-reader-token -o jsonpath='{.data.token}' | base64 -d; echo
```

**3. Paste it in Token, then Test it.** IT Factory asks the cluster what the account may do (`SelfSubjectRulesReview`) and refuses an account that may read Secrets or ConfigMaps, exec in a pod, or change anything (decision 14). From 2.4d it also says what the Dependency map can read: nodes, volumes, storage classes, CPU and memory (metrics-server); none of them is needed to add the cluster. **Add it:** the token becomes the vault account `k8s-cka-lab-read` (sealed, admins only), and the cluster is read at once.

**Check:** Sources and changes shows the cluster, its last reading and what it found: namespaces, pods, NetworkPolicies, the namespaces with no policy. On the **Map**, **Go to** a Deployment, a namespace or a label: its NetworkPolicies in and out, each line with its port and policy, and **Anything else** (a default deny closes the rest, or it is open). **Only what needs me** lists the namespaces with no policy, the workloads no policy selects, and the rules open to every namespace or to any address. Pods have no traffic seen: Flow logs see VMs only.

| If it says | Then |
|---|---|
| `The cluster refused the token: copy it again (step 2), or the ServiceAccount was removed.` | Step 2 again; if the secret is gone, step 1 again |
| `It may read secrets.` or `It may create, delete ...` | Another binding gives the account more: `kubectl get clusterrolebindings,rolebindings -A -o wide`, remove the bindings to `itfactory-reader` that the YAML did not make |
| `It may not list ...: apply the YAML again (step 1).` | `kubectl apply -f itfactory-security-read.yaml` |
| `Its certificate is not signed by a trusted CA. Publish that CA under Certificates first.` | Paste the cluster's own CA in **Its CA** (from its kubeconfig), or publish it in Certificates |
| `It does not answer.` | The API address, or a firewall between the IT Factory servers and port 6443 |

To stop reading a cluster: **Remove** in Sources and changes. Its vault account stays; an admin removes it in the vault, then `kubectl delete -f itfactory-security-read.yaml` on the cluster.

## Step 47. Clouds (2.4c)

**Administration, Clouds** (admins):
- **Providers:** the ones the company uses (AWS, Microsoft Azure, Google Cloud, OVHcloud, Scaleway, Nutanix NC2): turn one off, or **Add a provider**.
- **Add a cloud account:** its ids (account id; tenant and subscription; project), regions, environments, the owner team and who sees it (everyone, its team, admins only), the console address (a link for people), the vault accounts that hold its keys, and where it sits on the map: a site of **Places and links**, best a cloud site (type Cloud) in its region.
- **Its subnets in Network:** put a subnet in the account, or take it out. The Dependency map draws the account on its site, with those subnets inside.

**My clouds** (everyone, in the group **Vault** of the menu): your own accounts, such as a sandbox or a subscription of your own, with their keys in My secrets. Only you see what they hold; the admins see only that they exist (provider, account id, owner, last change: decision 9). **Share with my team:** the team sees the account, never your keys. **Ask to make it a company cloud:** an admin answers in Administration, Clouds; once approved it is a company account seen by admins only until they set it, and your keys stay yours.

**Typed and kept in 2.4c:** IT Factory calls no cloud API, and nothing leaves the lab (decision 13). Reading AWS, Azure and Google Cloud comes in 2.6, with their own security rules.

**Check:** in Administration, Clouds, open an account: **Its subnets in Network** lists the subnets you put in it. On the Dependency map, its site shows **Cloud accounts** with those subnets. Activity says `Cloud account added`, and `My cloud added` with the provider only.

## Step 48. Kubeconfigs in My secrets (2.4c)

**My secrets**, **Add a kubeconfig:** drop the file or paste it (YAML or JSON, 256 KB at most), with a name and what it is for. It is checked first: kind Config, and each context finds its cluster and its user. Then it is sealed whole with the vault key, like your other secrets: you alone see it, no admin, no team.

Without opening it, the page shows its clusters and their addresses, its contexts and the current one, how each user signs in (client certificate, token, or a command such as kubelogin), and when its certificates and CAs end. Open it: the file shows with its keys hidden. Then **Show the key**, **Download**, **Download one context** (that context with its cluster and its user, as a kubeconfig of its own), **Copy** (it leaves the clipboard after 30 seconds), **Replace** or **Delete**. Each Show, Copy and Download goes to your Activity and to syslog, never what it holds.

- **30 days before a certificate or a CA ends**, a banner on every page says so, with **Remind me tomorrow**.
- **A client certificate in `system:masters`** (kubeadm's `kubernetes-admin`) is marked: RBAC cannot limit it, and no one can take it back before it ends.
- **A command in it** (`exec`, such as `kubectl oidc-login`) is kept as text: IT Factory never runs it, and never reads a cluster with your kubeconfig (decision 15). Security reads with its own account ([step 46](#step-46-kubernetes-in-security-24c)).
- **On a read-only server**, a kubeconfig opens as a password does: once its line is in Activity and syslog, within the keeper's limits ([step 45](#step-45-a-read-only-server-24b)).

**Check:** My secrets, **Kubeconfigs**: your file, its clusters and when it ends. Open it: the keys are dots until **Show the key**.

| If it says | Then |
|---|---|
| `This is not a kubeconfig: it has no kind: Config.` | The file is something else, such as a single certificate or a Helm values file |
| `Context cka-lab-admin: its cluster cka-lab is not in the file.` (or its user) | The file was cut: take it again from where it came (`/etc/kubernetes/admin.conf`, or `kubectl config view --raw --minify` on the PC that has it) |
| `This is not YAML or JSON (line 12).` | A copy that lost its spaces: drop the file itself instead of pasting it |

## Step 49. Kubernetes inside the Dependency map (2.4d)

From 2.4d, each Kubernetes cluster that Security reads ([step 46](#step-46-kubernetes-in-security-24c)) is inside the Dependency map, **The whole company**. Its site shows it under **Kubernetes clusters**, with a dashed line to the AHV cluster its nodes run on; a click opens the level **Cluster**. Nothing is asked of the cluster when a page opens: the map shows the last reading (each scan slot, or **Read now** in Security).

**Before, on a cluster added in 2.4c:** apply the new YAML of step 46. In **Security**, **Sources and changes**, **Add a Kubernetes cluster**, **Copy the YAML**, then **Cancel**. On a PC with kubectl for that cluster:

```bash
cat > itfactory-security-read.yaml
```

Paste, press Enter, then Ctrl+D. Then:

```bash
kubectl apply -f itfactory-security-read.yaml
kubectl auth can-i list nodes --as=system:serviceaccount:itfactory-read:itfactory-reader
kubectl auth can-i list secrets --as=system:serviceaccount:itfactory-read:itfactory-reader
```

`list nodes` must answer `yes`, `list secrets` must still answer `no`. Then **Read now** on the cluster in Sources and changes.

**Nodes** (admins and the Security right):
- Each node with its role, its pod range, the VM behind it and the AHV host that VM runs on (the node is found by its address among the VMs of Prism Central), and the switch ports of that host.
- CPU and memory used (metrics-server) and asked for (the requests of its pods), and its pods. A node at 85 % of its CPU or memory, not ready, under pressure or cordoned is in amber, and under **Only what needs me**.
- **Where they are plugged:** the AHV hosts and their ports. **Storage (CSI):** each storage class with its driver, volumes, size, reclaim policy and the claims waiting for a volume. **Network (CNI):** the network plugin and its version, the pod ranges, the `kubernetes` Service, the LoadBalancer addresses with their subnet of Network, the subnets of the nodes.
- Click a node: where it is plugged, step by step, the agent of the network plugin on it, **Its VM page** and **Its AHV host on the map**.

**Namespaces** (everyone who may open the cluster): the namespaces in the middle, what comes in from outside on the left, what goes out on the right. Green lines are allowed by a NetworkPolicy; amber dashed lines are open because no policy limits them; amber lines come from every namespace; dotted lines are the cluster's own (`kube-system`). Click a namespace: its lines, each with its policy (a click opens the policy in Security). **Open** it (or double-click it): its workloads with their pods, each pod with its address and its node, its Services, the lines in and out, and **Anything else** (blocked by a default deny, or open). Click a pod: its node and AHV host, its status and restarts, CPU and memory used and asked for, its image, and **Its lines in Security**.

Seen traffic between pods comes when Hubble is read (a later version): the map shows what the policies allow, not what flows. IT Factory never opens a shell in a pod, never reads its logs and never reads a Secret.

**Who sees what:** admins and the Security right see every node and namespace. A team sees the namespaces it owns, and their site on the map:
- An admin gives a namespace to a team: **Namespaces**, click it, **Its team**. **As its label team= says** gives it back to the label.
- Or IT Factory reads the label `team=` on the namespace: the name of a team, in any case, with hyphens for spaces (`team=app-developers` for the team App developers).

The namespaces of other teams are locked boxes that say only their team. `kube-system`, `kube-public` and `kube-node-lease` are named for everyone. To label a namespace, on a PC with kubectl:

```bash
read -rp "Namespace: " NS
read -rp "Team, as in IT Factory, with hyphens for spaces: " TEAM
kubectl label namespace "$NS" team="$TEAM" --overwrite
```

It shows at the next reading.

**Check:** **Dependency map**, **The whole company**, **Go to** (Ctrl K) the name of the cluster: its nodes, each on its VM and AHV host, with its switch ports. **Namespaces**: the lines between them. As a person of a team that owns a namespace: **Go to** that namespace, its pods. Activity says `Namespace given to a team` and `Namespace team taken back`.

| If it says | Then |
|---|---|
| `The account of this cluster may not list its nodes: apply the YAML of Security again` | The new YAML, as above, then **Read now** |
| `metrics-server: not read` | metrics-server is not installed, or does not answer (`kubectl top nodes` says the same). The map shows what the pods ask for instead |
| `No node was found among the VMs of Prism Central (by its address)` | The nodes run elsewhere (bare metal, another hypervisor), or that Prism Central is not read yet ([step 24](#step-24-versions-from-prism-optional)) |
| `This cluster is not on the map, or not for you.` | A user whose team owns no namespace of the cluster yet: an admin gives one, or labels it |

## Step 50. IT operations (2.5a)

**Administration, IT operations** changes your Prism Centrals: names, subnets, storage containers, security policies, protection policies, recovery plans, and deletes. Every operation works the same way. You fill its form in, IT Factory asks each Prism Central what it has now, and shows each step it will write. **Nothing is written before the last button.** Then it writes the steps one by one, in a task: you can leave the page, stop after a step, and write a step again.

**50.1 The account that writes.** The accounts of the readings ([step 24](#step-24-versions-from-prism-optional)) stay read only. IT operations has its own.

1. In each Prism Central, an account with the role **Prism Admin**, the same name and the same password on both, such as `svc-itf-write@emeagso2026.local`. If Disaster recovery has an account already ([step 39](#step-39-the-map-disaster-recovery-ndb-and-the-business-view-23c)), it can serve: IT operations uses it as long as you choose no other.
2. In the **Vault**, that account, **with no approval** (IT Factory opens it by itself): **Add**, its name (the one that signs in to Prism Central) and its password, **Admins only**, **Approval** not ticked: an account that needs one is not in the list of the next step.
3. **Administration, IT operations, Settings** (at the top right), **The account that writes in Prism Central**: choose it, then **Test it**. Each Prism Central says `Signs in, every part answers, and it may write`, with its role and the version of its API. Then **Save**. The line under **Settings** says `Writes with` and its name.

From 2.6b, IT Factory asks each Prism Central the role of this account:

- **It only reads** (Prism Viewer, or another viewer role of Nutanix): **Settings** does not keep it, and every operation stops at its check, before the last button. When the role you read there is not the whole truth, tick **This account may write, whatever its role says**.
- **Its role is not known** (a role made by hand, or a group that the directory does not say): the first change tells. If Prism Central refuses it, the same kind of operation stops until you choose another account, or give it the role and press **Test it**.

**A step that failed.** In **Clean up**, one delete that fails does not stop the others: the change says **Failed**, or `1 of 3 failed`, each step says why with the words of Prism Central, and **Write it again** checks it once more, then deletes it. In the other operations the change stops at the step, and **Write step 2 again** goes on from there. Both are on the page of the change (**IT operations**, **Changes**, its name).

**50.2 The approval by another admin (optional).** In the same Settings, for each environment: **Runs at once**, or **Another admin approves**. At first, no environment needs an approval. Where it is on, four things wait for another admin: a delete, a security policy moved to Enforce, VMs taken out of a policy or a plan, and a new recovery plan. Creating and renaming never wait.

- Any admin but the one who asks can approve. The emergency account cannot. The number beside **IT operations** in the menu says how many wait for you (**To approve**). Once approved, the change goes on by itself.
- The environment of a VM is its category `Environment` in Prism Central, or else its cluster's. A subnet has those of Network, or else its clusters'. A container has its cluster's, a policy or a plan those of its VMs. One environment that needs it is enough.
- Turning it off again waits for another admin too. It can be turned on only once another admin has signed in since 2.5a.
- **Disaster recovery follows the same choice** (from 2.5c): a recovery plan an admin asks for, VMs an admin adds to one, and the VM of someone else an admin takes out. The check says it before the last button. What users ask always waits for an admin, and the owner of a VM still takes it out alone, with a reason.

**50.3 The operations.**

| Operation | What it does |
|---|---|
| **Same name on every cluster** (**Reconcile names** before 2.5d) | For a VLAN or a container that has another name on each cluster. One line for each VLAN, one column for each AHV cluster. Choose the name to keep, tick, **Rename**. A recovery plan that maps the old name follows. The old names are kept 30 days: **Put the old names back**. Prism Central cannot rename a container that holds disks: IT Factory creates the good one, moves the disks one VM at a time while the VMs run, then deletes the old one. From 2.5d, what Kubernetes (NKP) or NDB finds by its name is never renamed: the page says `its name stays`, and the other clusters can take that name. **Leave as they are**, with the reason, takes a line off the list |
| **New subnet** | A name and a VLAN on the clusters you tick, then in **Network**. The virtual switch of each one is listed as soon as the page opens, and one press takes the same one on every cluster that has it (`vs1 on 3 clusters`). **With IPAM**: a range, a gateway, and a pool on each cluster if you want one. **Without**: the name and the VLAN are enough. **For VPCs**: an external network, with NAT or without. From 2.5d, also on the clusters of a vCenter, as a port group (50.6). The VLAN must also be allowed on the switch ports: IT Factory does not change the switches |
| **New storage container** | The same name and settings on each cluster |
| **New security policy** | A category, the VMs you pick with their tier, and the rules, proposed from what Flow logs saw in 14 days. It starts in Monitor: nothing is cut |
| **Monitor to Enforce** | What the policy would cut, flow by flow: **Allow it** adds a rule, **Cut it** leaves it out. **Back to Monitor** runs at once, whatever the environment |
| **New protection policy** | Copies on another cluster, every minute to every week, and the recovery plan that starts the VMs there, with test subnets |
| **Take VMs out** | Each VM with its security policy, its protection policy and its recovery plan: tick what it leaves |
| **Delete** | A subnet, a container, a policy, a plan or a category. First what still uses it, then why, then its name to type. IT Factory looks once more just before. **Create it again** makes the same one, from the settings kept in the change |
| **Clean up** (2.5d) | What nothing uses any more, on every Prism Central, in one list (50.7) |

Each change has a number (`CHG-0041`), its steps, who asked, who approved and why. **Activity** has one line for each step (`Prism Central step written`), also sent to syslog.

**50.4 What people may ask for (optional).** In Settings, tick **A security policy for my application**, **A storage container**, **Copies for my VMs**. They show in **IT demands**, **Forms**, under **My VMs**. A person sees only their own VMs (their owner in Prism Central, or a project named after one of their teams), and the machines of other teams without their name or address. A manager approves first (it needs a group with the **Manager** right). Then an admin opens the demand and presses **Open it in IT operations**: the form is filled in. Once written, the demand is done.

**50.5 The version of the Nutanix API.** Each Prism Central says which version it has, and IT Factory changes only the number in its addresses when v4.0 is gone. After an upgrade of Prism Central, there is nothing to do. This command tries every address, on every Prism Central, and changes nothing. It prints no name of yours:

```bash
cd /opt/it-factory
sudo docker compose exec app python -m itfactory prism-check
```

| If it says | Then |
|---|---|
| `Choose the account that writes first` | 50.1 |
| `Signs in, but these parts do not answer: microseg (403)` | The role of the account does not cover that part: give it **Prism Admin**. `404`: that service is off in Prism Central (microseg: turn **Microsegmentation** on) |
| `Prism Central stopped answering, after 4 tries` | Look at that Prism Central, then **Write step N again**: IT Factory first looks at what is there, so nothing is written twice |
| `Nothing was deleted: 1 VM card is on it now` | Someone used it after the check. Take it out, then **Write step N again** |
| `is not empty yet (a recovery point or an image can be in it)` | The old container stays. **Delete** it later, when its recovery points have expired |
| `No other admin has signed in since 2.5a` | Ask another admin to sign in once, then turn the approval on |

**Check:** the **test guide** (`documents/2.5/` of the handover) goes through every operation with test objects named `itf-test`, then cleans up.

**The projects of Prism Central 7.6 (2.6k).** From 7.6, a category and a security policy belong to a project, and a policy acts on the VMs of its own project only. IT Factory asks Prism Central for the project of each VM you pick:

- **New security policy** makes the categories and the policy in that project, and says so in its steps. VMs of two projects need two policies: the check stops there. **In a project there are no hit logs:** no rule is proposed, Flow logs show nothing of these VMs, and **Monitor to Enforce** cannot say what it would cut. Test each access yourself before Enforce.
- **New protection policy** and a new **recovery plan** refuse a VM of a project: on 7.6, the guide of Nutanix says that its copies fail, and that its failover may fail. The policies made before 7.6 go on as they are.
- A Prism Central older than 7.6 works as before. A change of 2.6j that failed with `project association check failed` stays failed: make a new one. The categories it had made outside the project do no harm: **Clean up** takes them out.

**50.6 Port groups in vCenter (optional, from 2.5d).** **New subnet** and the **Delete** of a subnet can also write in vCenter: a port group on a standard vSwitch, on each host of the cluster, or on a distributed switch, once. It needs an account of its own; the readings keep their read-only one.

1. In vCenter, a role with three privileges: **Host, Configuration, Network configuration**; **dvPort group, Create**; **dvPort group, Delete**. Give it to an account such as `svc-itf-vcenter@emeagso2026.local`, on the vCenter at the top of the inventory, with **Propagate to children**.
2. In the **Vault**, that account, with no approval, **Admins only**.
3. **IT operations, Settings**, **The account that writes in vCenter**: choose it, **Test it**. Each vCenter says `Signs in, and may create and delete port groups`, or the privilege that is missing. Then **Save**.

A host that has the port group already, with the same VLAN on the same switch, is left as it is. Nothing is deleted while a VM or a VMkernel adapter uses it. `vSwitchNutanix` is never offered: it is the link between a host and its CVM. This was written with a stand-in vCenter: try it first with a VLAN that nobody uses.

**50.7 What nothing uses (from 2.5d).**

- **Clean up** lists, for every Prism Central, the subnets with no VM card, the empty storage containers, the volume groups with no VM and no iSCSI client, the security policies that are only saved or secure no VM, the protection policies and recovery plans with no VM, and the categories on nothing. Each line says why, and whether its delete needs an approval. Tick, say why, type the name (or `delete 5`).
- The same things have the mark **Not used** with **Delete** on their own page: **Subnets and VLANs**, **Storage**, **Security**, **Backup and replication**, **Disaster recovery**, and the page of a cluster for its volume groups.
- **What is never offered:** an inactive protection domain (on the cluster that receives the copies it is the normal state, and its delete would delete them), the management network, what a recovery needs on the other site, what Kubernetes or NDB finds by its name.
- **Subnets and VLANs, Delete** (**Administration, Network**): tick one or more subnets, **Delete**, then where: IT Factory, each cluster of each Prism Central, each vCenter. Where VMs use it, it is refused with their names. **Take it off the list anyway** takes it out of IT Factory only.
- **Volume groups** (the page of a cluster, **Volume groups**): each one with the VMs and the iSCSI clients connected to it, its volume claim in Kubernetes, its database in NDB. A volume of Kubernetes with nothing connected is not offered: add that cluster in **Security, Sources** for IT Factory to know it ([step 46](#step-46-kubernetes-in-security-24c)). One that NDB made is NDB's to delete. **The data goes with a volume group: there is no Create it again.**

## Step 51. The Management view and the Application view (2.5e)

**Where:** your browser, as an admin: **Administration, Components**, then the **Dependency map**.

Each component is in one view, by its type:

| View | What is in it |
|---|---|
| **Management**, what runs the platform | Prism Central, vCenter, NSX, NDB, Kubernetes clusters, the clusters with their CVMs and hosts, network, storage, DNS and directories, power |
| **Application**, what runs for people | Databases by engine, applications, the namespaces of Kubernetes |

To move a type to the other view: **Administration, Component types**, **Edit** on the type, **View in Components**.

**51.1 The Management view.** A Prism Central opens on its clusters, a Nutanix cluster on its CVMs, a CVM on the host it runs on. A VMware cluster opens on its ESXi hosts. A management cluster of Kubernetes opens on the clusters it deployed. The chip on the right is the last known state: `Read at 21:40`, `Running`, `In maintenance`. A state older than a day is grey, with its date: what ran then may not run now. **Open** is the page of the component, and **Edit** is on that page.

**51.2 What comes by itself:**

| What | When | Its team |
|---|---|---|
| Each database and each clone of an NDB | At each reading of that NDB | The team with the name of the project of its VMs in Prism Central |
| An application for each value of the category **AppType** of your VMs (not Default or Unclassified) | At each reading of a Prism Central that has **Add what the readings find** on | The same |
| Each Kubernetes cluster that Security reads | At each reading in Security | The same |

What you rename, delete or change stays so: a reading never writes over it, and does not add again what you deleted. A database that is gone from NDB says **Gone**, and stays until you delete it. **A user sees a database or an application when one of their teams has it**; with no team, the admins only. To give it one: its page, **Edit**, **Team**. An NDB that must add nothing: **Edit** it, untick **Add its databases to Components**.

A namespace belongs to an application when it has its name (`orders`, or `orders-prod`), or when its label `app.kubernetes.io/part-of` says it. The namespaces of the platform (`kube-system`, `kommander`, `cert-manager` and others) are not in the Application view: the map of the cluster has them all.

**51.3 The page of an NDB.** **How it is built**: IT Factory finds its form from its VMs.

| Form | How it is recognised |
|---|---|
| Single | One VM has the address of the NDB, and one cluster is registered in it |
| Multi-cluster | One VM has its address, and it has an agent on other clusters |
| High availability | No VM has its address for itself: two HAProxy share it, with three API nodes and three repository nodes |

The parts are found by the names of the VMs: `ndb` or `era` in the name, with `haproxy`, `api`, `repo` or `agent`. If your names say something else, press **Change it**, choose the form, and the VMs of each part. The page also has the databases it deployed, its start order, and what stops with it.

**51.4 The map.** At the top of **The whole company**, the switch **Management | Application**. In Application, press a database or an application: what it **runs on**, its **DB servers** or its VMs, the thing itself, and who **needs it** (from Components, and from Flow logs). **Managed by**, in the dashed frame, is apart: the database goes on when they stop. **Go to** finds a database by any of its names.

**51.5 Versions.** **Versions in use** has the versions of Oracle, SQL Server, PostgreSQL, MySQL, MariaDB and MongoDB in the Application view, as NDB gives them.

**51.6 Read an NSX Manager** (4.x). IT Factory reads its Tier-0 and Tier-1 gateways, its segments, its uplinks and its BGP neighbours, over HTTPS, with GET only.

1. In NSX Manager, **System**, **User Management**: a user with the role **Auditor**. Put it in the vault, opening without approval. A user of a directory is written `user@domain`, as in NSX.
2. In IT Factory, **Administration, Components**, **Add a component**, type **NSX Manager**, its name and its FQDN. In **NSX Manager**, below: its address, the account, **Save component**. It is read at once.

Each Tier-1 gateway with its segments goes to **VPCs and overlay**, the network of a Tier-0 to the outside to its external networks, and a segment on a VLAN gives its name to that VLAN in **Network**. What cannot be added is said, with its reason. Nothing is changed in NSX. It is written from the reference of the NSX API and tried on a stand-in: on your first NSX Manager, compare the page **What it has** with NSX.

**51.7 Once, after the update from an older version:**

1. Read each NDB: its page, **Edit**, **Read now**. Its databases come in the Application view. Or wait for the next automatic scan.
2. Read each Prism Central: **Read now**. The applications come, and the state of each node and CVM.
3. On each Kubernetes cluster, apply the YAML of Security again: **Security**, **Sources and changes**, **Add a Kubernetes cluster**, **Copy the YAML**, then **Cancel**. On a PC with kubectl for that cluster:

```bash
cat > itfactory-security-read.yaml
```

Paste, press Enter, then Ctrl+D. Then:

```bash
kubectl apply -f itfactory-security-read.yaml
kubectl auth can-i list clusters.cluster.x-k8s.io --as=system:serviceaccount:itfactory-read:itfactory-reader
```

On a management cluster, the last line must answer `yes`. On a cluster without Cluster API, kubectl warns that the server does not have this type: nothing more to do there. Then **Read now** on the cluster in **Sources and changes**. A cluster it deployed that Security does not read yet is named in Components, such as `edge-1 (not in Security yet)`: add it there ([step 46](#step-46-kubernetes-in-security-24c)).

4. If you had arranged the folders of the tree yourself: **Arrange the folders**, **Back to the usual folders**, then your changes again.

**Check:** **Administration, Components**: the two cards **Management** and **Application**, each with its number. Open an NDB, then **See them all**: its databases. On the **Dependency map**, **Application**, one of them: its cluster, its DB servers, and **Managed by** with the name of the NDB. Activity says `Databases added from NDB`, `Applications added` and `NSX read`.

| If it says | Then |
|---|---|
| `Its VMs are not known` beside an NDB | The cluster its VMs are on is not read here, or their names say nothing: read that Prism Central, then **Change it** on the page of the NDB |
| A database with **Gone** | It is not in that NDB any more. Delete its component when you do not need it |
| `NSX refused this account` | Its user name, its password, or a role that is not Auditor |
| `This does not answer like NSX Manager (Policy API)` | The address is not an NSX Manager, or a proxy answers in its place |
| `Not added: ... overlaps ... of the physical network` | A segment that its gateway announces has a range that **Network** has already: change one of the two |

## Step 52. Restore to any minute (optional, 2.5f)

**Where:** **Maintenance, Restore to any minute**, as a maintenance admin. It is off until you turn it on.

The nightly backup and the export to S3 go back to the last copy. This goes back to **any second of the last 30 days**: PostgreSQL sends each change to a bucket of Nutanix Objects within a minute, encrypted (AES-256), with pgBackRest. It is for the database that comes with IT Factory, on one, two or three servers. With your own PostgreSQL, back it up there.

**52.1 Turn it on.**

1. In Nutanix Objects, make an **empty bucket** for it, such as `it-factory-pitr`: another one than the bucket of the exports. Give its access key the right to read, write, list and delete there. Publish the CA of Objects in **Certificates** if it is not done.
2. Fill in the address (a name, as in the certificate of Objects), the bucket and the keys, or tick **The address and the keys of the export to S3**. Then **Turn it on**.
3. The bucket is tried first, with a small file. Then IT Factory builds the image `it-factory-pg` on each server (PostgreSQL 18 with pgBackRest, from the Debian packages of PostgreSQL), PostgreSQL restarts once, and the first full backup goes to the bucket. IT Factory does not answer for about 20 seconds.
4. **Make a new break-glass file** ([step 40](#step-40-the-break-glass-file-23c)): it carries the bucket, its keys and the **key of its encryption**. Without that key, nobody opens the bucket, you neither.

The database still has no way out, except to this bucket: IT Factory adds a small container, `it-factory-bucket`, that leads there and nowhere else, and cannot read what passes (TLS goes from PostgreSQL's container to Objects). With three servers PostgreSQL is on the network of its server, and needs none.

Each week a full backup, each night the differences, and the changes as they happen. What is older than 30 days goes by itself. Each week, every file of the bucket is read back and checked: a backup with a damaged file is in red on the page, with what to do. The page says the oldest minute it can go back to, the last change in the bucket, and the size.

**52.2 Go back to a minute.**

1. **Restore a minute**: the day and the time, to the second, in your time. **Restore it beside the database**: it goes into a new database, never over the one in use.
2. Compare: accounts of the vault, components, demands and lines of Activity, then and now.
3. Choose:
   - **Keep it as a backup file**: the file of `scripts/backup.sh` of that minute, in `backups/` on the server, and one day on the page, **Download**. Take one account out of it on a test server, for instance.
   - **Switch everyone to it**, after typing `switch`: what was done since that minute is lost. The database in use is saved first in `backups/`. IT Factory stops for about a minute, then everyone signs in again.
   - **Drop it**. A restored minute that nobody uses is dropped by itself after two days.

**52.3 The only server is lost.** On a new VM, `scripts/rebuild.sh` asks where from: type `minute`. It needs the master key, and the bucket, its keys and the key of its encryption, from the break-glass file. It gives back the last second that reached the bucket: a minute lost at most, not a day ([6.7](#67-one-server-a-new-vm-from-the-last-export)).

**52.4 In the shell:** `sudo bash scripts/pitr.sh status`. With two or three servers, the one whose PostgreSQL takes changes makes the backups, and the others have the same settings, ready to go on. A server added later takes them too.

## Step 34. The Dependency map in three views

From 2.2. Nothing to install: the map is built from Components and from what each Prism Central says ([Step 24](#step-24-versions-from-prism-optional)); VM traffic comes from Flow logs ([Step 28](#step-28-flow-logs-optional)).

**Where:** your browser, **Dependency map**. Three views, then **Start order** (beside them from 2.5e) and the older ones under **Other views** (By levels, Map, Tree, List).

- **Where it runs:** each Prism Central is a frame with its clusters as cards: capacity (CPU, memory, storage used), VMs, storage containers, volume groups, subnets, protection, or **Not protected** in red. Clusters without a Prism Central are apart; the switch fabrics are below (click one: the clusters cabled to it light up). **Open a VM** finds a VM by its name or address.
- **What it needs:** one service in the middle (a component that is not a Prism Central, a cluster, a node, a CVM or a switch), what it needs on the left, what uses it on the right. **+N more** goes one step further, **Fold** puts it back, a box goes to the middle with a click, **Back** returns. A dashed arrow: it works with limits without it. Where a service runs is a tag (`on anna · pc-workload1`), never a line. **If it stops** lists what stops with it and what works with limits.
- **VM traffic:** the last 24 hours of Flow logs, by group: the AppType category of a VM, a component that has the address, or the address alone. The group in the middle, who talks to it on the left, what it talks to on the right, the ports on the arrows (dashed: dropped), and the table of every flow with its connections, actions and policies.

**Start order**, after a power cut. From 2.5a it follows the stages of a real start, and the dependencies inside each stage:

| Stage | What is in it |
|---|---|
| 1. Power | A UPS, a PDU: the type **Power** (new), or a type of yours with one of these words |
| 2. Network | Switches, firewalls, routers: the ones the others depend on first |
| 3. Storage arrays | The type **Storage** |
| 4. Nodes and hosts | Nodes, ESXi hosts, physical servers |
| 5. CVMs | Each with its node |
| 6. Clusters | AHV, ESXi, VMware, Proxmox… |
| 7. DNS and directories | What all the others ask for a name or a sign-in |
| 8. Prism Central and vCenter, with NSX and NDB when you have them | An NDB in high availability says its own order: repository, HAProxy, API nodes, agents |
| 9. Databases | Those of NDB, and yours |
| 10. Kubernetes clusters (2.5e) | Their nodes are VMs; the applications in them start by themselves |
| 11. Applications and the other VMs | Applications, servers that run on a cluster |
| Last | The VMs of each cluster, with how many were on at the last reading (admins) |

A stage with nothing in it is not shown. A dependency that this order cannot follow, such as a cluster that needs a DNS it carries, is said under **Good to know**. To shut down, begin with the last step. Print it: IT Factory may be off too.

**The page of a cluster** opens on top of the page you are on: click a cluster card, a cluster in Environments (**Clusters**, then a button per tab), or **Its page** in **Administration, Components**, list. Tabs: **Overview** (its nodes with host, CVM and IPMI addresses, what stops if it stops), **Storage** (containers, RF, used, compression, deduplication, erasure coding), **Volume groups**, **Networks** (its subnets of Network, their name on the cluster, VLAN, AHV IPAM pool), **Protection** (protection domains of Prism Element, protection policies of Prism Central with their RPO and where they replicate) and **VMs** (by AppType, with a search, 200 at a time).

**The page of a VM:** from the VMs of a cluster, from Open a VM, from **VM page** next to its address in a subnet of Network, or from the traffic of another VM. Its categories, where it runs (Prism Central, cluster, host, storage container), its disks, its subnets (the subnet of Network that holds each address, given by the cluster's IPAM pool or static), what protects it or **Not protected**, and its traffic: a small map and a table. **Escape** closes it; **Back to the cluster** goes back.

**An admin makes VMs components:** in the page of a cluster, **VMs**, tick them, then **Make the VMs ticked components**. Each becomes a component of type **VM** that needs its cluster, so it is in What it needs and in what stops with the cluster; its addresses follow the VM at each reading. A VM whose name a component already has is left out and said.

**Overlay subnets from Prism** (and from NSX, 2.5e): **Administration, VPCs and overlay**, **From Prism** lists the overlay subnets each Prism Central has and IT Factory has not, with what adding each one does: added to its VPC here, or a new VPC with the routing read from Prism (No-NAT when the VPC announces routable prefixes or its external subnet has no NAT) and the external network of the same name. A No-NAT subnet that overlaps the physical network or a routed subnet of another VPC is **Refused**, as in **Add a VPC**; one behind NAT that overlaps Network is allowed and said. Tick, then **Add**: nothing changes before, and nothing is changed in Prism.

**Components, list:** a **Capacity** column for each cluster, and **Sort by** CPU, memory or storage used.

**Environments:** **All**, **Servers** and **Clusters**, each with its count, and an **Environment** filter.

**Activity** says `VMs made components` and `Overlay subnets added from Prism`. **Check:** open **Dependency map**: your Prism Centrals and their clusters are there with their capacity, after a reading. Open a cluster, then **VMs**, then a VM.

## Step 53. Menus and groups (2.6d)

**Where:** your browser, as an admin: **Administration, People, Menus and groups**.

Each directory group of **Groups and rights** has a line, each menu a column: Environments, Dependency map, Security, Disaster recovery, Backup and replication, Storage, Network, Cluster booking, My secrets, My clouds, and Databases (used from 2.6e). Press a cell to change it, then **Save**:

| Level | What the group gets |
|---|---|
| **Hidden** | Not in the menu. Its address says **Not shown to you**, with **Ask the admins**; the server refuses the calls of its pages (403), and Activity says `Hidden menu asked`, once a minute |
| **Sees it** | Its pages, for what the person or their team owns. The level of every menu after the update |
| **Manages** | Also its part of Administration and its approvals: Network (Subnets and VLANs, DNS, VPCs and overlay), Cluster booking (Cluster deployment, the answers), the Dependency map (Places and links), My clouds (Clouds), Disaster recovery (its requests), Security (the Security right). A person whose group manages a menu finds **Administration** at the bottom of the menu, with that part only |

- Someone in several groups gets the widest level of each menu. **Admins see everything**: the group of Admin has no line.
- Always there for everyone: Vault, Approvals, Projects, IT demands, API forms, Check a file, Certificates.
- **My secrets** hidden: the person's secrets stay, unseen, until their group sees the menu again. **Environments** hidden: the page goes, its rows still back the accounts of the vault.
- **Asked for a menu:** what people ask with **Ask the admins**, with why, under the grid. **Answer and close** writes a few words for them.
- Activity: `Menus changed` (the group, each menu from and to), `Menu asked`, `Menu ask answered`.

**Check:** sign in as a user of a group whose Disaster recovery is Hidden: it is not in the menu, and `#Recovery` says **Not shown to you**.

## Step 54. The red button (2.6d)

**Where:** your browser, as a maintenance admin: **Maintenance, Red team**; then as a member of the red team: **Red button**, first in the menu.

1. **Maintenance, Red team:** the directory group of the red team (its members give a phone code at each sign-in), and the local accounts in it, made first in **Maintenance admins**, each with a phone code. Without a group, two local accounts at least, so that two can open it again. Your phone code, then **Save**. Activity and syslog: `Red team changed`. While IT Factory is closed, nobody joins the red team.
2. **In an incident**, a member opens **Red button**: **All of IT Factory** or **One menu**, why (only the red team reads it), their phone code, then **Close IT Factory now**.
   - **All of IT Factory:** everybody else is signed out at once, admins, maintenance admins and the emergency account too; a sign-in gets the red page; the vault, the read-only servers and the tasks stop for them (a task stops after the step it is in, nothing new starts, no scan and no reading). Backups, copies between the servers, syslog and the monitoring go on. The red team keeps its menus and the vault.
   - **One menu:** it leaves the menu of everybody but the red team, admins included; the rest works.
3. **Open it again:** two members, each with a phone code: the first presses **Ask to open it again**, a second one presses **Open it again** within 30 minutes. Activity and syslog: `Closed by the red team`, `Red team asked to open again`, `Opened again by the red team`, with the names, never why.

**If no member can sign in any more,** the last way, on the console of the server, as root (Activity and syslog say it):

```bash
cd /opt/it-factory
sudo bash scripts/red.sh status
sudo bash scripts/red.sh open
```

**Check:** a test with two local accounts of the red team: close one menu, sign in as another person, the menu is gone; open it again with the two members.

## Step 55. Databases from NDB (2.6e)

**Where:** your browser: **Administration, Components** for the NDB, then **Administration, Applications, Databases**, then **Applications, Databases**.

1. **The NDB:** its component in **Administration, Components** has the address of NDB and its vault account (an NDB Super Admin: NDB has no account that only reads). IT Factory reads with it, and runs with it what an admin does for someone else.
2. **Administration, Applications, Databases:**
   - **NDB servers, sharing, backups:** what the owner and the AD group get in NDB by tag (Lab FULL and FULL, Staging FULL and VIEW, Production VIEW and VIEW), and how long the backups of a deleted database stay (Lab: deleted with it; Staging and Production: 7 days, 90 at most with **Keep longer**).
   - **Entries of the forms:** the engines of **New database**. PostgreSQL is ready; Oracle, SQL Server, MySQL, MariaDB and MongoDB come with the requests of their NDB forms. The time of the daily snapshot.
   - **Sizes and limits:** the largest database by tag, and the GB added at once (0: no limit).
3. **Menus and groups:** the menu **Databases** of the group **Applications** is seen by every group after the update (Kubernetes, Object storage, Files and AI start hidden). **Sees it:** a database for oneself, in Lab and Staging. **Manages:** also Production, and for another person.
4. **Applications, Databases, New database:** the tag, the NDB, the engine, **Single VM** or **High availability** (3 database VMs and 2 HAProxy VMs, a virtual IP from the network profile), the profiles of that NDB, the backups and the AD group. **Check before running** shows each step; **Create it** asks your NDB user name and password when the database is yours (never kept: NDB records you as its owner). For someone else, the NDB account of IT Factory makes it, then shares it with them; a person who is not a user of NDB is said, to add from the directory.
5. **On each database:** **Add storage** (the commands before and after, on its VM, for admins only), **Delete** (its backups kept by its tag), then **Keep longer** or **Delete now**. Each runs as a task in **Running tasks**.

Activity and syslog: `Database asked`, `Database made`, `Database not made`, `Database delete asked`, `Database deleted`, `Database backups end soon`, `Database backups kept longer`, `Database backups deleted`, `Database storage added`, `Databases changed`. Monitoring: `itfactory_database_backups_days_left`.

**To confirm on your NDB 2.12** (Jerem, 21 December 2026): the address of the list of groups of NDB (IT Factory asks `GET /era/v0.9/groups`; until then a share with an AD group may say **not shared**, the database is made), and the delete of a time machine at the end of its backups (`DELETE /era/v0.9/tms/{id}`; if NDB refuses it, the row says so and the backups stay).

**Check:** as a user who sees Databases, make a database in Lab with your own NDB login: it is **Made**, with its passwords in **My secrets**; delete it: it is **Deleted**.

## Step 56. A server called by its address (2.6f)

**Where:** your browser, **Certificates** (or **First start**).

Some servers answer on their address with a certificate that names their server only: NDB with its own `*.nutanix.local`, for one (Jerem, 22 December 2026: "we may sometimes needs to use the ip and not fqdn"). IT Factory then refuses them, even with their CA trusted: **Its certificate is for another name**.

1. **Certificates, Trust the CA of a server:** type the address with its port (`10.0.0.70:443`), **Look at its certificates**. If its CA is not published yet: publish it first (**Publish as CA**, after comparing the SHA-256 fingerprint with your PKI).
2. **Call it by its address:** the names of its certificate that IT Factory trusts. Pick one, **Use this name**. Every call to that address then checks its certificate for that name (a wildcard such as `*.nutanix.local` is checked as `it-factory.nutanix.local`), and still goes to the address. Activity: `Certificate name set`.
3. **In First start**, a step that stops for a certificate does the same in the step: **Trust it and read again**, then **Check it for … and read again**. Nothing is trusted without a press: the password of the account goes to whatever answers at that address.
4. **Check it for its address again** takes it off (Activity: `Certificate name removed`).

Better, when you can: a certificate from your PKI that names the address too. A server that signed its own certificate, with no certificate authority, still needs one from your PKI.

**Check:** First start or Components reads that server by its address.

## Step 57. The Software library (2.6g)

**Where:** the server for its disk, then your browser: **Administration, Applications, Software library**, then **Applications, Software library**.

One place for what the lab installs from: vendor files, sources, ISOs, disk images. A file is kept only when its SHA-256 is the one of its vendor or its project.

**1. Give it a disk of its own.** ISOs are big: on the disk of the system, they would fill it. Add an empty disk to the server (500 GB or more), then:

```bash
cd /opt/it-factory
lsblk -do NAME,SIZE,MODEL
read -rp "The new, empty disk, such as sdb: " D
sudo wipefs -n "/dev/$D"
```

**The last command must print nothing.** If it prints something, the disk is not empty: stop here.

```bash
sudo mkfs.xfs -L itf-library "/dev/$D"
sudo mkdir -p /srv/it-factory-library
echo "LABEL=itf-library /srv/it-factory-library xfs defaults,noatime,nofail 0 0" | sudo tee -a /etc/fstab
sudo systemctl daemon-reload
sudo mount /srv/it-factory-library
sudo chown 10001:10001 /srv/it-factory-library
sudo chmod 700 /srv/it-factory-library
echo "LIBRARY_DIR=/srv/it-factory-library" | sudo tee -a .env
sudo docker compose up -d
```

**Check:** **Administration, Applications, Software library** shows the size of that disk. Without this step, the library uses a Docker volume on the disk of the system. On Kubernetes: `library.size` in the values of Helm.

**2. Administration, Applications, Software library:** the AD groups that see each product (vendor files: nobody but who manages the library, until you say so; sources and Linux: everyone with the menu), the note shown before a download, the proxy, how long a link is valid, how many updates are kept.

**3. Menus and groups** ([step 53](#step-53-menus-and-groups-26d)): the menu **Software library** is hidden from every group. **Sees it:** downloads. **Manages:** uploads, fetches, builds, retires, and opens its part of Administration.

**4. Upload:** choose the file, correct what its name says, paste the SHA-256 **from the page of the vendor**. The file goes in parts of 16 MB: a page closed or a network cut goes on when you choose the same file again. Another SHA-256, and nothing is kept.

**5. Fetch from a project site:** choose the product, then its **major version**, then its **version** (2.6j). Both lists are read on the site of the project when you choose the product. The major versions NDB 2.12 lists come first; the newest version NDB lists for one VM and for high availability is already chosen, and the line under it says on which system NDB lists it, and whether the build sets use it. It warns, it never blocks. **Type another version** is there for the others, and when the site cannot be read. Then **Show its address**, and **Fetch**. Only the sites listed in Administration are called. A project that publishes no SHA-256 (MySQL, PostGIS, Keepalived, the archives of GitHub) is kept **as first seen**, and the list says so. A version that is not the newest may have moved to the archive of its project: for Rocky Linux and MySQL, the archive is tried by itself.

**6. On each file:** **Download**; **Link for a VM** (a command and a cloud-init line, for this file only, valid 6 hours); for an ISO or a disk image, **Add to Prism Central**: Prism Central copies it from the library and checks its SHA-256. **Prism Central must trust the certificate of IT Factory** and reach it. **Copy from Prism Central** does the other way.

**7. Retire, then delete.** A retired file is hidden and still there for what uses it. To delete it: **Ask to delete**, then another person who manages the library approves.

**8. Its views (2.7b).** **Distributions:** Red Hat Enterprise Linux, Rocky Linux, Oracle Linux, Ubuntu, Windows and your golden images, one line for each version, with its **ISO**, its **disk image (qcow2)** and its **OVA** side by side. **Applications:** databases, their extensions and high availability, Nutanix, command line tools, third party. **Container images** ([step 66](#step-66-the-container-registry-27b)) and **Build sets** ([step 58](#step-58-build-a-golden-image-for-ndb-26g)) have their own. The search looks in Distributions and Applications together.

**9. Your own applications (2.7b).** **Applications, Add an application**, at the end of the page: its name, such as HYCU, and its family (one of the list, or a new one, such as Backup). Or in **Upload**, in the list of products: **Not in the list: add it**. At first only who manages the library sees it: an admin gives it to groups in **Administration, Applications, Software library**. **Remove this application** is on its page while it has no file.

**10. Fetch from Oracle (2.7b): the database, Grid Infrastructure and what else your cart holds.** Under your Oracle agreement, with your own account:

1. On **edelivery.oracle.com**, choose the release and the platform, accept the agreement, then **WGET Options**: download **wget.sh**, and **Generate Token**. The token ends after one hour.
2. **Applications, Oracle Database** or **Oracle Grid Infrastructure, Fetch from Oracle**: choose **wget.sh**. The page shows the files it names, and in which of the two each one is kept. Tick those you want, type the version where it is empty, and paste the SHA-256 of Oracle's page (**View Digest Details**): without it, the file is kept as first seen, and the list says so.
3. Paste the token, then **Fetch**. The files come one after the other: each one must begin before the token ends. The page can be closed.

IT Factory reads the script and never runs it. **The script and the token are kept nowhere:** not in the database, not in Activity, not in a log. The script holds your name and your e-mail: do not send it to anybody. `OPatch` and the release updates come from **My Oracle Support**, which has another script: download them on your PC, then **Upload**. SQL Server: **Upload** too.

The backup of the database holds the list and the SHA-256 of each file, **not the files**. With two or three servers, a file is on the server that took it: the others say so.

Activity and syslog: `Library upload started`, `Library file kept`, `Library file refused`, `Library fetch started`, `Library fetch failed`, `Library link made`, `Library link used`, `Library file retired`, `Library deletion asked`, `Library file deleted`, `Image sent to Prism Central`, `Image on Prism Central`, `Image refused by Prism Central`, `Image copied from Prism Central`, `Library disk filling up`, `Software library changed`, `Library application added`, `Library application removed`. Monitoring: `itfactory_library_disk_bytes`, `itfactory_library_files`.

**Check:** upload a small file with its right SHA-256: **SHA-256 right**. Again with one character changed: **Refused, nothing kept**.

## Step 58. Build a golden image for NDB (2.6g)

**Where:** your browser, **Applications, Software library, Build sets**. For who manages the library.

One set for each profile of NDB, **each built on one VM:** NDB makes the servers of a cluster from its image. The versions are those of the release notes of NDB 2.12; **Not listed** warns, and never blocks.

| Set | What it holds | Rocky Linux 9.7 | Rocky Linux 10 | Ubuntu 24.04 |
|---|---|---|---|---|
| **pg18** | PostgreSQL, single instance | 18.6 | 18.6, not listed | 18.6 |
| **pg18-ha** | PostgreSQL HA: with Patroni, etcd, HAProxy and Keepalived | 18.6 | 18.6, not listed | 18.6 |
| **pg17** (2.7e) | PostgreSQL 17, single instance | 17.11 | 17.11, not listed | 17.11, not listed |
| **pg17-ha** (2.7e) | PostgreSQL 17 HA: Patroni 4.0.5, etcd 3.5.12; on Rocky Linux 9.7, HAProxy 2.8.9 and Keepalived 2.2.8, as NDB lists them with 17 | 17.11 | 17.11, not listed | 17.11, not listed |
| **mysql** (2.6k) | MySQL with Group Replication, Clone and MySQL Router: single instance and high availability | 8.4.5 | 8.4.11, not listed | 8.0.45 |
| **mariadb** (2.6k) | MariaDB with mariadb-backup: single instance | 10.11.20 | 11.8.4, not listed | 11.8.4 |
| **mongodb** (2.6k) | MongoDB, mongosh and the database tools: single instance and replica set | 8.0.34 | 8.0.34, not listed | 8.0.34, not listed |

PostgreSQL, MySQL and MariaDB are compiled from the source of their projects. **MongoDB comes from its official release files**, compared with the SHA-256 its project publishes: its compiler and its tools are fetched during its own build, and it takes hours. Its database tools are compiled here.

**What the VM needs:** Rocky Linux 9.7, Rocky Linux 10 or Ubuntu 24.04, x86_64, 2 vCPU and 4 GB at least, 12 GB free on its first disk (22 GB for MySQL, 16 GB for MariaDB), SSH, a user with `sudo`, and **an empty disk for the software** (10 GB or more). With 4 + 2 more empty disks: the data striped over 4, the logs over 2.

**Rocky Linux 9 is at 9.9 now** (November 2026), and NDB 2.12 lists 9.7. A VM on 9.7 whose repositories say only `9` takes the new packages from 9.9. If the image must stay on 9.7, first point the repositories of the VM to your mirror of 9.7 (BaseOS, AppStream and CRB), with EPEL 9. The step **The packages** writes the release that the VM has. When a package is missing on your mirror, that step stops and names it.

1. **Open** a set on its system: its steps, with their commands, and **What NDB 2.12 says**. **Build it on my VM**.
2. **Read its SSH key**, compare it with the console of the VM, tick **It is this VM**. Nothing was sent to the VM yet.
3. The user and the password (used now, never kept), or its private key. The proxy if the VM needs one. **Check the VM** only reads: the system, the disks, the network.
4. **The disks:** found by itself (one empty disk: the software; seven: 1 + 4 + 2, by their sizes), or **My own layout**. Only empty disks are taken.
5. **Format … and build.** IT Factory puts a key made for this build and a sudo rule for one program on the VM; the steps then run inside the VM. Close the page if you want: about 25 minutes with 2 vCPU for PostgreSQL, a few minutes for MongoDB, about 45 minutes for MariaDB, more than an hour for MySQL: give the VM 4 to 8 vCPU for the time of the build.
6. At the end the VM restarts, the final tests run, and the key, the rule and the sources are removed. **Every service is stopped, and none starts with the VM.** **A server to use now** (every set but pg18-ha) gives a database that runs, and starts with the VM.

**Attached to each good build:** the **runbook** (`.md`: from the access to the server to the end, each step with its commands, its check and what the check answered) and the **script** (`.sh`: the same alone, on a VM that IT Factory does not reach). **Keep its sources in the library** saves them in one file: the next VM does not need the project sites.

**If a step fails:** the VM is left as it is, the page says which step and why. Correct it, then **Go on from this step**; or **Leave this VM**, which removes the key and the rule.

**Is it ready for NDB? (2.7e)** Every set has one more step, **What NDB asks of the VM**, and the final tests end with its checks. It follows the document of Nutanix for a reference VM and the list of `ndb_linux_prechecks.sh`, the check script of NDB.

| It does | It does not |
|---|---|
| Installs the programs the checks look for: lvm, cron, rsync, zip, lsof, lsscsi, the iSCSI tools, sshpass, cloud-init | Install firewalld or iptables-services: the checks do not ask for them, and a firewall would appear at the next start |
| Turns on cloud-init and cron for the next start | Change SELinux. When it is enforcing, a **LOOK** line says that the checks want it permissive: your choice |
| Makes the user **`ndb`** (field **The user NDB signs in with**; `none` when the VM has yours), with `sudo` without a password in `/etc/sudoers.d/90-ndb`, and the umask 0002 | **Give that user a password.** Nobody can sign in with it until you do: `sudo passwd ndb` (none of `; : ! ( )` in it, Nutanix KB-20450), or an SSH key in its home |
| For PostgreSQL, writes the limits of the document in `/etc/security/limits.d/90-postgres.conf` | Install the Python packages of Patroni in the system: they stay in `/opt/patroni`. The line `pip_packages` of the checks can say NO, as it does in the document of Nutanix |

Its checks: the programs, cloud-init, cron, `/tmp` and `/var/tmp` (mode 1777, not `noexec`), `sudo` without a password, its `secure_path`, no `requiretty`, the umask, cron for the user. **A server to use now** has no such step and no such user.

**Tried in my workspace (2.7e):** the step and its checks, for real, on Ubuntu 24.04: 10 checks OK and the line about the password; it stops with the right words on a `requiretty` line and on a user name that is refused. **Not tried:** on Rocky Linux; against the real `ndb_linux_prechecks.sh` (IT Factory does not have it); a registration in NDB. **PostgreSQL 17 was never built for real:** its script is the one of 18 with other versions, the tag `REL_17_11`, the etcd file and the Patroni package were fetched and their sums compared. The first build on your VM is the test.

Then in NDB, by hand until 2.9: part 6 of the runbook, which begins with the password of `ndb` and the check script of NDB. **For MongoDB on Rocky Linux, it begins with SELinux:** the guide of NDB asks for it to be disabled before the VM is registered, and says how to turn it on again on the servers NDB made.

Activity and syslog: `Build VM read`, `Build started`, `Build good`, `Build failed`, `Build stopped`, `Build went on`, `Build left`, `Build file downloaded`.

**Tried in my workspace:** Ubuntu 24.04, both sets from start to end, over SSH, with the restart and the final tests (pg18-ha in 26 minutes, pg18 as a server to use in 21), **Stop** then **Go on from this step**, **Leave this VM**, and the sources taken from the library. **Not tried there:** Rocky Linux 9.7 and 10 (no image of them there), the format of the disks (no LVM there), HAProxy 2.9.16 and 3.4.6 (haproxy.org not reached: 2.9.0 took its place), and NDB. So make the first build of each system on a test VM.

**The sets of 2.6k:** tried on Ubuntu 24.04 only, and MongoDB in its version 8.0.23 (the workspace could not reach the site of the project for 8.0.34). The first build on Rocky Linux, or of another version, goes on a test VM.

**Check:** the build says **Built and tested**, and on the VM `systemctl is-enabled patroni etcd haproxy keepalived postgresql` says `enabled` for none.

## Step 59. Several accounts with the same user name (2.6h)

**Where:** your browser, **Vault**, **Add** or **Edit**. For admins.

Until 2.6g the vault took one `admin` only. Now an account is its **user name** and what it opens, **For**: `admin` for `AWX`, `admin` for `Prism Central pc-1`, `admin` for `Prism Central pc-2`. Each has its own password, its own rights and its own Activity. The two together are unique.

1. **User name:** the name that signs in, alone: `admin`, not `admin-pc1`. IT Factory signs in with exactly this name, and **Copy user name** copies it.
2. **For:** type a part of the name and choose the component, or write your own words, such as `AWX`. A component that has a row in Environments is added to **Where it is used**.
3. **Leave For empty** for a service account that opens several systems, such as `svc-itf-ro`.

**What is filled by itself:**

- **First start:** `admin`, `administrator`, `root`, `nutanix` and `administrator@vsphere.local` are kept for the Prism Central, the vCenter or the NDB you add. Another user name is shared when its password is the same, and kept for this one when it is not. Before, First start stopped there.
- **Components, Edit, Versions from Prism** (vCenter, NDB and NSX too): one of these user names, with **For** still empty and no other component read with it, gets the name of this component.
- **A component you rename:** its accounts follow.
- **New database** keeps `postgres` for `PostgreSQL <name>`; **Cluster deployment** keeps `admin` for `Prism Element <cluster>` (`<cluster>-admin` until 2.6g).

**After the update,** your accounts are as they were, with **For** empty. For one you had to call `admin-pc1`: **Edit**, put back `admin` in **User name**, choose the Prism Central in **For**, **Save changes**. Its password, its servers and what uses it stay.

**In the vault (2.6j),** what an account opens has its own column, **For**: press **Account** or **For** at the top to sort by it. An `admin`, `root` or `nutanix` that does not say it shows **Not filled yet**, and an admin fills it from there (**Say what it opens**).

**Check:** the vault, search `admin`: one line for each, with what it opens in the column **For**.

## Step 60. DevOps tools and the icons (2.6j)

**Where:** **Applications, DevOps tools**. The tools of your team, in one place: whether they answer, their version, their certificate, who opens them and how. IT Factory only asks them (GET, over HTTPS): it never changes anything there, and it does not run a job.

**1. Menus and groups** ([step 53](#step-53-menus-and-groups-26d)): the menu **DevOps tools** is hidden from every group. **Sees it:** opens the tools and reads them. **Manages:** adds, changes and takes out, and chooses the icons.

**2. Add a tool:** what it is, its name, its address. That is enough: it is read at once, then every 5 minutes (an admin changes the number at the bottom of the page).

| Tool | Without an account | With an account (read only) |
|---|---|---|
| AWX, Ascender | Up, version, certificate | Job templates, last jobs, hosts. In AWX: a user with the role **System Auditor** |
| GitLab | Up, certificate | Version, projects. The password of the account is a token with `read_api` |
| Harbor | Up, version, which part is not healthy | Projects, repositories, its disk |
| Gitea, Forgejo, Jenkins, SonarQube, Nexus, Argo CD, Grafana, Prometheus, Vault, OpenBao, Authentik | Up, version when the tool says it, certificate; **Look at it** when it answers but is not well (Vault sealed, for example) | Nothing more |
| GitHub | A link: it is outside the lab, and never called | |
| Another tool | Whether its page answers, and its certificate | |

- **Its certificate must be trusted.** Publish the CA in **Certificates** first ([step 26](#step-26-trust-the-ca-of-a-server-optional)): there is no way to skip it. A certificate that ends within 30 days is said on the tile.
- **The account that reads** is one of the vault, without an approval. **The account to open it with** gives **Copy user name** and **Copy password** to who may see it, with its rules and its line in Activity. With 2.6h, call it `admin` and let **For** say `AWX awx-1`.
- **Asks for a sign-in, or opens by itself:** IT Factory cannot type a password into another site. A tool opens by itself only when it uses the sign-in people already have (your Active Directory through SAML or OpenID Connect, or Authentik). Set that in the tool, then tick **It signs people in by itself**.
- **Who sees one tool:** everyone with the menu, or some AD groups.
- A person who manages the menu and does not see an account cannot send its password to another address: choosing another address asks for the account again.
- **Down:** the tile is red at the first missed reading, and Activity says **Tool does not answer** at the second one, so that one lost call is not an alarm. For Prometheus: `itfactory_devops_tool_up`.
- **Command line** (Ansible, OpenTofu, Terraform, Packer, kubectl, Helm) are files of the Software library: fetch them there ([step 57](#step-57-the-software-library-26g)).

**3. The icons: Administration, Applications, Application icons.** Choose a PNG, a JPEG or a WebP of any size: your browser takes the empty border off, makes it 128 by 128, and shows it before it is kept. **Choose several pictures** takes a whole folder: `awx.png` goes to AWX, `postgresql.jpg` to PostgreSQL; correct what is wrong in the list. The same icon shows in DevOps tools, in the Software library and in Databases. Without one, the initials show.

- An SVG is refused, because it can carry a script: export it as a PNG first.
- IT Factory comes with no logo. A logo belongs to its owner: check that you may use it.

**Check:** the tile of AWX says **Up** and its version. **Read now** on its page changes the hour of the reading.

## Step 61. The DNS records of Active Directory (2.6k)

**Where:** **Network, DNS records**. For admins. It needs a directory of Administration, Directories, that is an Active Directory whose DNS is on its domain controllers.

**1. Read the records.** The first time, press it; after that they are read every night, from 01:30. The account that reads the directory for the sign-ins is enough, and reading changes nothing.

**2. The list:** each host name with its address, its reverse record, what Network says of this address, and whether it answered the last scan. **To look at** keeps what is wrong: a reverse record that says another name, an address in no subnet, a name that did not answer for 30 days.

**3. The account that writes** (at the bottom of the page). Make an account in Active Directory for this only, such as `svc-itf-dns`, **never a domain administrator**, and add it to the vault without an approval. Choose it, then **Test its rights**: IT Factory asks the directory what this account may do in each zone, writes nothing, and gives the commands to run on a domain controller where a right is missing.

**4. New record, Change, Remove.** Type or tick, say why, and read **What will be written**: the name, its reverse record, and its address in Network. Nothing is written before the last button.

- **Remove** shows what is known of each name first: its last answer, its VM, its computer in Active Directory. A name that still answers is not ticked.
- Never touched here: the domain controllers, the names that begin with `_`, the zones of other domains. Other records of the same name (a second address, IPv6, text) stay.
- Where the environment of the subnet asks for it ([step 50](#step-50-it-operations-25a), the approvals), another admin approves first.
- After it, the page asks each DNS server until all of them give the new answer. Windows shows a change of the directory after some minutes: it reads the directory every 3 minutes, and other sites wait for their replication.
- **Undo** writes again exactly what was there. It refuses when somebody changed the same record since.

**5. Fill Network: Network, Subnets by VLAN, Compare with Active Directory.** The addresses that Network does not have, and the subnets of Active Directory Sites and Services. Tick, then **Add**. What a person typed is never replaced; an address in a DHCP range, a gateway, or one that Network gives to another name is left alone, and the line says why. **Add new addresses by itself every night** does the same without you, for new addresses only: one you released does not come back.

Activity and syslog: `DNS records read`, `DNS record added`, `DNS record changed`, `DNS record removed`, `DNS record put back`, `DNS change asked`, `DNS change approved`, `DNS change refused`, `DNS records changed`, `Addresses added from Active Directory`, `Subnets added from Active Directory`.

**Check:** **New record** with a name made for the test, such as `itf-test.` and your domain, and a free address. On your PC, a few minutes later:

```powershell
Resolve-DnsName itf-test.lab.example
```

Then **Remove** it, and **Undo**, and **Remove** it again.

## Step 62. The journal of a project (2.6k)

**Where:** **Projects**, open a project. Its owner, the people of its team and the admins write; everyone who opens Projects reads.

1. Choose **Done**, **Ticket**, **It works**, **Problem** or **Planned**, write one line, **Add**. A ticket says with whom it is open, its number and its page; a planned line has its day.
2. A ticket stays on top, in **Still open**, until **Close the ticket**. A planned line goes to its day, until **Done**; after its day, it is in **Still open** too.
3. **On the cards of Projects:** the last news, the tickets open and with whom, what comes tomorrow, and **No news for 9 days** for a project that is silent for more than a week.
4. **My day** (beside Vertical and Horizontal): what you did today in every project, what comes in the next seven days, your open tickets. **Copy as text** for your team or your manager.

**Files of a project:** PDF, Word, Excel, PowerPoint, Visio, draw.io, pictures, text, CSV, and from 2.7b **`.sh`, `.yaml` and `.yml`**, 10 MB each. IT Factory never runs one: it gives it back as a download. A script or a YAML file with a password in clear is refused, with its line.

**No password here:** a text that looks like a password or a key is refused. The lines are encrypted in the database; Activity says that a line was added, never its text.

**Check:** add a line; the card of the project shows it.

## Step 63. Access: the accounts of a server, an application, an environment (2.7a)

From 2.7a, the user name and the password are where the work is: on a server in **Environments**, on the page of an application, a database or a VM, and on a whole environment. A person sees there the accounts they may use, and nothing about the others.

**1. Link an account.** As an admin, two ways:
- **On the thing itself:** open the server in **Environments** (or the page of an application or a database), the card **Access** (**Accounts that work here** on a server), the button **+**, then choose the account.
- **In the account:** **Vault**, the account, **Edit**, **Where it shows**: a whole environment, applications and components, or servers one by one.

An account linked to an application shows on its servers too, one linked to an environment on each server of it, and on those that join later. An account whose **For** is a component shows on that component without a link.

**2. RBAC settings.** In the form of an account, the table **RBAC settings** says what each team may do: **Copies it**, or **Copies it, after an approval**. **Everyone else** has its own line: **Does not see it** keeps the account for the teams of the table. Below, who answers, and for how long it opens. The rights stay on the account: a link only shows it.

**3. As a user:** **User name** and **Password** copy it, **SSH key** downloads the key, **Open SSH** and the other ways open the server with this name. **Ask for access** sends the request without going to the vault; the line says **Waiting for**, then **Open until** with the hour. Each copy is written in Activity, as in the vault, and leaves the clipboard after 30 seconds.

**Good to know:** the same password on a whole environment opens many servers at once. Give such an account an approval, or **Different password in each environment**.

From 2.7a the pages say **RBAC settings** where they said who can see, who can use or who may write (Jerem, 23 December 2026).

**Check:** link an account to an application of your team, then sign in as someone of the team: the account is on the page of the application and on its servers. Someone of another team does not see it.

## Step 64. The clusters of NKP (2.7a)

**Applications, Kubernetes** shows the clusters of Nutanix Kubernetes Platform: their versions, their node pools, their nodes and what needs someone. It only reads. The state of the nodes is read **every minute**: a node that stops shows there within a minute, with its reason.

**1. Your management cluster first.** If Security does not read it yet: [step 46](#step-46-kubernetes-in-security-24c), with its API address and its token. The clusters it manages come with it, with their pools, their machines and their upgrades.

**2. If Security reads it already, apply the new YAML once** on it, and on each cluster that Security reads. A yellow band on the page says which cluster needs it, with **Copy the file**. On a PC with kubectl for that cluster:

```bash
cat > itfactory-security-read.yaml
```

Paste, press Enter, then Ctrl+D. Then:

```bash
kubectl apply -f itfactory-security-read.yaml
kubectl auth can-i list machines.cluster.x-k8s.io --as=system:serviceaccount:itfactory-read:itfactory-reader
kubectl auth can-i list secrets --as=system:serviceaccount:itfactory-read:itfactory-reader
```

On the management cluster the answers are `yes`, then `no`. The token does not change. Then **Read now** on the page.

**3. The other clusters.** Without anything more, you see their pools, their nodes and whether they are ready. For their CPU and memory, their pods and their namespaces, let Security read each of them too (step 46 again, on that cluster).

**4. Add it to Components:** a cluster that only its management cluster knows is seen by admins and the Security right. The button on its page makes it a component: give it a team, and the team sees it.

**5. Keep the files of NKP in the Software library** (optional today, needed by the next version, which runs `nkp` for you): **Applications, Software library**, **Upload**, the program `nkp` for Linux, the bundle without internet and the image of the nodes, from the Nutanix portal. The product **Nutanix Kubernetes Platform** and the version are read in the name of the file.

**6. Give the menu to your groups:** **Administration, Menus and groups**, **Kubernetes**, **Sees it**. A team sees the clusters whose component is theirs, and the namespaces it owns ([step 49](#step-49-kubernetes-inside-the-dependency-map-24d)).

**What the page says first,** the worst on top: it does not answer, a node not ready (since when, and why), an upgrade that runs or stopped, a node on the way, a node nearly full, a node closed to new pods, a disk still waiting, and **2.19.0 is available** when the management cluster is ahead. **Upgrade** lists the pods that may not be stopped now: an upgrade would wait for them.

**What it asks of a cluster:** two short lists each minute (its nodes, their use), five more from a management cluster. With more than 300 machines, these five every five minutes. Nothing is asked when a page opens.

| If it says | Then |
|---|---|
| **It does not answer** | The API address, a firewall on port 6443, or the token: Security, Sources and changes, **Read now** says the reason. The page keeps what the cluster said last |
| No pool and no autoscaler | The cluster is not managed by a cluster that IT Factory reads: do step 1 for its management cluster |
| **Used now** is empty | The cluster has no metrics-server, or only its management cluster is read (3) |
| No version of NKP | Its name is not in the class of the cluster: send me the line of `kubectl get clusterclass -A` |

**Check:** **Applications, Kubernetes**: your management cluster and the ones it manages, each with its nodes. Stop one worker of a test cluster (in Prism Central, Guest shutdown): within two minutes the page says **1 node not ready**. Start it again: the line goes.

## Step 65. The menu in groups (2.7a)

From 2.7a the menu on the left has 7 lines in place of 26 (Jerem, 23 December 2026: "less entries on the left menu panel by default and more sub menus"). Nothing to do: the pages, their addresses and their rights are the same.

| Group | Its pages |
|---|---|
| **Vault** | Accounts (the vault as before), Certificates, My clouds, My secrets |
| **Requests** | Approvals, Cluster booking, IT demands |
| **Projects** | One page |
| **Applications** | Overview, AI, Business applications, Databases, DevOps tools, Files, Kubernetes, Object storage, Software library |
| **Infrastructure** | Backup and replication, Disaster recovery, Environments, Storage |
| **Network and security** | Dependency map, Network, Security |
| **Tools** | API forms, Check a file |
| **Administration** | IT operations; Requests (Certificates, IT demand forms); People; Applications (Application icons, Databases, Software library); Infrastructure; Network; Settings (Activity, Export, First start, General settings, Licences, Logs and monitoring) |
| **Maintenance** | Servers (Add-ons, Deployment and recovery, Logs, Maintenance mode, Updates); Data (Break-glass export, Database, Replication, Restore to any minute); Safety (Keys, Maintenance admins, Red team) |

- One group is open at a time: the one of the page, or the one you press.
- The number beside a closed group adds up what waits inside.
- Someone who sees only one page of a group has that page in the menu, with no group.
- **Phone code**, **Text size and font**, **My AD password**, **Open the demo** and **Sign out** open under your name, at the bottom.
- **On a phone,** the page comes first: the menu is behind the button **Menu**, with the number of what waits.

**Check:** sign in on a phone: the page is there without scrolling; **Menu**, **Applications**, **Databases** opens the page and closes the menu.

## Step 66. The container registry (2.7b)

The images of Kubernetes, inside IT Factory (Jerem, 23 December 2026, 12:24): those of NKP for your clusters, those of your teams, and copies from Docker Hub. It is off until you turn it on. It is a service of its own (zot 2.1.24): an update of IT Factory does not stop it, and your clusters go on taking their images.

**1. The room.** One NKP version needs about 60 GB free while it loads, less after. 200 GB is comfortable.

```bash
df -h /data; docker info -f '{{.DockerRootDir}}'
```

- **Docker keeps its files in `/data/docker`, and `/data` has 100 GB free or more:** nothing to do.
- **Else,** give the registry a folder on a big disk. For a disk mounted on `/srv/it-factory-registry`:

```bash
sudo chown 10001:10001 /srv/it-factory-registry
cd /opt/it-factory && echo 'REGISTRY_DIR=/srv/it-factory-registry' | sudo tee -a .env
```

**2. Turn it on.** As a maintenance admin: **Administration, Applications, Software library**, **Container images**, **Turn it on**. It takes about one minute: the server downloads the program from GitHub (236 MB) and checks its SHA-256. The same from the server:

```bash
cd /opt/it-factory && sudo bash scripts/setup-registry.sh
```

If the server does not reach GitHub: download `zot-linux-amd64` of version 2.1.24 on your PC (https://github.com/project-zot/zot/releases), put it in `/opt/it-factory/addons/registry/zot`, then the same button.

**Check:** **Test it** writes a small image, reads it and removes it: it says **Works**.

**3. Its address** is the name of IT Factory with port 5443, over HTTPS, with the certificate of IT Factory. Your clusters must reach this port. If a CA of yours signed this certificate, publish that CA in **Certificates** first: the nodes need it.

**4. Load an NKP version.** **Applications, Software library**, upload the bundle without internet of NKP (`nkp-air-gapped-bundle_v2.19.0_linux_amd64.tar.gz`), then **Container images**, **Load an NKP version**. IT Factory checks the room first, sends the images with `nkp push bundle`, then reads each one again. A version is **Complete** only when none is missing. You can close the page. If it stops, load it again: what is there is not sent twice.

**5. Docker Hub (optional).** The same page of Administration: a user name and an **access token that only reads**, made in Docker Hub, never your password. It serves for what you tick:

- **The registry:** an image that is missing is copied from Docker Hub once, then kept. Only for the folders you list (`library`, `mesosphere`, `nutanix`), never for the folder of a team.
- **New clusters that take their images from the internet.**
- **This server,** for the images of IT Factory itself (it ends the error 429).

Leave it empty on a dark site.

**6. RBAC settings of the images.** A group may see them, upload in its own folder (`shop/`), delete there, or load NKP. A team gets its own account for `docker push`.

| Account | May | For |
|---|---|---|
| `registry-pull` | Read | The nodes of the clusters |
| `registry-push` | Read and write | IT Factory only. Nobody can copy it |
| `team-shop` | Read, and write in `shop/` | One team |

**What to know.** With several servers of IT Factory, the registry is on one of them. Its images are not in the export of IT Factory: after a loss, load them again from the bundles. An image that a cluster uses cannot be deleted.

| If it says | Then |
|---|---|
| This server cannot reach the address of zot | Put the program in `addons/registry/zot`, as in 2 |
| The registry does not answer | `cd /opt/it-factory && sudo docker compose logs --tail 50 registry` |
| The disk of the library does not let a program run (noexec) | Mount the disk of `LIBRARY_DIR` without `noexec` |
| This version of nkp has no option … | Nothing was run. Send me the line, and `nkp push bundle --help` |

## Step 67. Change NKP: new cluster, pools, nodes, upgrade (2.7b)

From 2.7b IT Factory writes in NKP, from version **2.19**. An older one is only read. **Nothing is written before you see the steps and press the last button.** Before that, NKP itself is asked whether it accepts the change (a dry run).

**1. The account that writes.** **Administration, Applications, Kubernetes**, card **Read and write account of IT Factory**: **See the file**, copy it, and apply it on the **management cluster** only:

```bash
cat > itfactory-nkp-write.yaml
```

Paste, press Enter, then Ctrl+D. Then:

```bash
kubectl apply -f itfactory-nkp-write.yaml
kubectl auth can-i create nkpclusters.clusters.nkp.nutanix.com -A --as=system:serviceaccount:itfactory-write:itfactory-writer
kubectl auth can-i get secrets -A --as=system:serviceaccount:itfactory-write:itfactory-writer
kubectl auth can-i delete nkpclusters.clusters.nkp.nutanix.com -A --as=system:serviceaccount:itfactory-write:itfactory-writer
```

The answers are `yes`, `no`, `no`. **Copy the command** gives the one that shows its token: paste the token on the page, **Test and save**. It is kept sealed in the vault. **Take it away** stops all writing.

**2. RBAC settings.** On the same page, for each directory group, for all the clusters or for one: **Sees them**, **Changes the nodes**, **Upgrades**, **New cluster**, **Approves**. An admin may do everything.

**3. Approval by another person.** Tick the environments where a change waits for somebody else, **Production** first. Nobody approves their own change.

**4. Change something.** **Applications, Kubernetes**, a cluster:

- **Change** on a pool: its number of nodes, or the autoscaler between two numbers.
- **New pool.**
- **Upgrade to …**, now or at a time you choose. The management cluster goes first, and that one is upgraded with `nkp`, not from here.
- **New cluster** in the list: start from a cluster that works, its sizes and its networks are copied.

Each page checks the room with one host lost, the free addresses, the project, the versions and the image of the nodes. For a new cluster and an upgrade, the images must be in the registry first (step 66).

**Begin with a test cluster:** one node more in a pool, then one less.

**What IT Factory does not do:** delete a cluster (its account has no right to), or upgrade the management cluster. It is on purpose.

| If it says | Then |
|---|---|
| The management cluster says no | Its own words are under the line: nothing was written |
| This version of nkp has no option … | Nothing was run. Send me the line, with `nkp create cluster nutanix --help` |
| Waits for an approval | **Requests, Approvals**, for another person |
| An upgrade that waits for a pod | A pod may not be stopped (PodDisruptionBudget): the page names it |

## Step 68. The first cluster of NKP, made from this server (2.7b)

With no management cluster yet, or for another one beside it: **Applications, Kubernetes**, at the bottom of the list, **make it from this server**. Admins only. IT Factory starts a small temporary cluster in the Docker of this server, that one makes the real cluster in Prism Central, gives it the management, then goes away. About one hour.

**1. What this server needs:** 8 GB of memory free, 20 GB free where Docker keeps its images (**both** `docker info -f '{{.DockerRootDir}}'` and `/var/lib/containerd`), and a way to Prism Central and to the network of the nodes.

```bash
free -g; df -h "$(docker info -f '{{.DockerRootDir}}')" /var/lib/containerd
```

**2. Load that NKP version** (step 66): its bundle gives the images, the program `nkp` and the image of the temporary cluster.

**3. Allow this version once.** For this work, `nkp` uses the Docker of the server, so it is as strong as root. So only root says which program may run. The page gives the whole line, with the three SHA-256, ready to paste. It looks like this:

```text
sudo bash /opt/it-factory/scripts/nkp-allow.sh 2.19.0 SHA256_OF_NKP SHA256_OF_KUBECTL SHA256_OF_THE_IMAGE
```

Compare the first one with the program you downloaded from the Nutanix portal. `sudo bash scripts/nkp-allow.sh list` says what is allowed, `remove 2.19.0` takes it back.

**4. Fill the five pages, look at the checks, Start.** The updater runs it, never the web pages. No update of IT Factory can start during it.

**5. At its end:** the cluster is in Components, its addresses in Network, its kubeconfig and the account of its dashboard in the vault, and a runbook in its page. Then do step 67 for it, to make the next ones.

**If it fails:** the page keeps the last lines, with no password. **Clean up this server** removes the temporary cluster. VMs already made in Prism Central stay: look at them, then delete them there.

## Step 69. Live monitoring (2.7c)

Know within a minute that something is broken, and who it affects (Jerem, 23 December 2026). IT Factory reads your Prism Centrals and your vCenters each minute, keeps the numbers, and says what to look at. **It only reads.** It is off until an admin starts it.

**1. What it uses.** The Prism Centrals and the vCenters of **Components**, with the accounts of the vault that read them already: nothing to add. In Prism Central the role **Prism Viewer** is enough; in vCenter the role **Read-only**, given on the vCenter itself with **Propagate to children**.

**2. Start it.** **Administration, Live monitoring, Start live monitoring**. The first look comes within a minute. The table says for each source when it was read, in how many seconds, with how many calls, and what it refused to give. **Leave out** stops one source.

**3. Give the menu.** It is hidden for everybody but the admins. **Administration, Menus and groups**, **Live monitoring**: **Sees it** for the groups you choose. A person sees what is on the VMs of their teams, the same rule as **Network, VMs**; an admin sees everything. **Manages** gives the settings of this page too.

**4. The page, Infrastructure, Live monitoring:**

| Part | What it says |
|---|---|
| **Now** | What to look at, the worst first: since when, which environment, which team. **I am on it** tells the others. Under it, what just happened, and who did it |
| **Clusters** (admins) | Each cluster with its CPU, its memory, how long its disks take to answer; then its hosts, its datastores and its curves |
| **VMs** | Those to look at, all, those of Production, yours, those too big. One VM: its disks, CPU, memory and network, **What could slow it**, its last good backup, what happened to it |
| **Backups** | From HYCU ([step 70](#step-70-hycu-as-monitoring-27c)) |
| **History** | The alerts and the changes of the last days, with a search |

**5. The limits.** The same page of Administration: from which number it is a warning, from which it is critical, and for how many minutes. A cluster may have its own, on its page in Live monitoring. An alert ends by itself, 3 points under its limit.

| Limit | Warning | Critical | For |
|---|---|---|---|
| CPU or memory of a host | 80 % | 95 % | 10 minutes |
| Datastore, disks of a cluster, backup target | 85 % | 95 % | At once |
| The disks of a VM answer in | 10 ms | 20 ms | 5 minutes, and only when it asks 20 reads and writes a second or more |
| A VM waits for a processor | 5 % | 10 % | 10 minutes |
| CPU of a VM | 90 % | – | 15 minutes |
| Memory of a VM | 95 % | – | 15 minutes |
| Memory a host takes back from a VM | 64 MB | – | 10 minutes |
| Packets a VM loses | 60 a minute | – | 10 minutes |

**6. How long it is kept:** 7 days by the minute, then 90 days by the hour (the average and the highest). You can change both. The page says how much room it takes in the database. It is not in the backup of IT Factory: after a restore, it starts again.

**7. Where the alerts go:** the page, and, when they are on, **syslog** (once when it begins, once when it is over) and **Prometheus and Grafana** ([step 17](#step-17-logs-and-monitoring-optional)): download the dashboard again from **Logs and monitoring** and import it over the old one, it has a new row. No e-mail in this version. For "who changed what", no syslog has to be set in Prism Central or in vCenter: IT Factory asks them each minute.

**8. ESXi on Nutanix.** CPU, memory, datastores and VMs come from vCenter, how the disks answer comes from Prism: each curve says from which one. The page of the cluster and **Storage** use the numbers of vCenter too.

**How much it asks:** about ten calls a minute to a Prism Central, and one more for each 100 VMs every 5 minutes; a few to a vCenter, in one session. A source that says it is busy is asked less at a time. The table gives the real number.

## Step 70. HYCU as monitoring (2.7c)

IT Factory reads the HYCU controller of your lab: its jobs each minute; its VMs, its policies and its targets every 15 minutes. **It starts nothing in HYCU, no backup and no restore.**

**1. In HYCU,** with a user whose role only reads: the menu at the upper right, **API Keys, New**. Give a name, such as `it-factory`, and an end date if you want one. **The key is shown once.** With two-factor authentication on, HYCU takes only a key; without it, a user name and its password work too.

**2. In IT Factory, the vault:** **New account**, named for example `itf-hycu`, with the key as its password, and no approval. Never send this key in a chat or in an e-mail.

**3. Its CA** in **Administration, Certificates**, if HYCU has a certificate of your own CA ([step 26](#step-26-trust-the-ca-of-a-server-optional)).

**4. Administration, Live monitoring, Add HYCU:** a name, its address with its port, such as `https://hycu.lab.example:8443`, **With an API key**, the account of the vault, and the day the key ends. **Save** reads it at once, and says what it found.

**5. What you get:** **Backups** in Live monitoring, with **Jobs**, **Every VM** and **Targets**; on the page of a VM, its last good backup. The alerts: a backup that failed (critical when it failed twice, or when the VM has no good backup in time); a VM of Production with no good backup for 24 hours, of Staging for 72; a VM of these environments with no policy; a target almost full or that fails its test; the end of the licence and of the key, 30 days before.

**6. The backups by environment** are on the same page of Administration: the number of hours for each one, 0 to ask nothing.

| If it says | Then |
|---|---|
| HYCU refused the API key: is it revoked, or past its date? (or the user name or the password) | Make a new key in HYCU and put it in the account of the vault, then **Look now**. With a user name: HYCU may ask for two factors, so make a key and choose it in **Change** |
| … is not signed by a trusted CA | Its CA in **Certificates** (3) |
| Not given, vms (or targets, policies): … | The role of this user in HYCU does not show them. The rest is read |
| A VM is not found on its page | HYCU and Prism Central do not give it the same number: tell me the version of HYCU |

## Step 71. The machines for nkp (2.7d)

The program `nkp` starts a small temporary cluster in a container engine, so it is as strong as root where it runs. From 2.7d it runs on **Linux VMs of their own**, and no longer on the server that holds your vault. The whole guide, with the VM to make, its cloud-init file and what to do when something fails, is **[docs/NKP-MACHINES.md](docs/NKP-MACHINES.md)**. In short:

**1. Make the VM:** Rocky Linux 9 or 10, RHEL 9, or Ubuntu 22.04 or 24.04; 4 vCPU, 16 GB of memory, one disk of 128 GB; Podman or Docker (IT Factory installs Podman from the repositories of the machine when there is none); a user that may use `sudo`. It must reach Prism Central (9440), the network of the nodes, and IT Factory (443, and the port of the registry). `deploy/cloud-init/nkp-machine.yaml` makes such a VM: put your public key in it first.

**2. Administration, Applications, Kubernetes, The machines for nkp, Add a machine:** its name, its address, the user, and **its password or its private key, used once and never kept**. **Read its SSH key**, compare the fingerprint with the one the machine shows (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`), tick that it is the same.

**3. Look at it:** IT Factory signs in and reads only: the system, the container engine, the room, the memory, what the machine reaches. A red line says what to correct. Nothing is changed yet.

**4. Set it up.** The page lists what will be done there, then does it in about 5 minutes: a user `itfactory-nkp` with one folder, `/var/lib/it-factory-nkp`; one program of IT Factory, the only thing this user may run with `sudo`; a key that IT Factory makes for itself and keeps sealed in its database, which opens from the address of IT Factory only; the program `nkp` of the versions of your library, their SHA-256 compared on both sides.

**5. Which Prism Centrals it works for:** none ticked means every one. With several sites, put one machine beside each Prism Central.

**6. What it does then:** the first cluster of NKP (step 68, with **Machine for nkp** chosen on the last page), and an NKP version sent to the registry (step 66). One job at a time for each machine; with two machines, two clusters are made side by side. The page of a machine shows what runs, how the last jobs ended, **Look again**, **Stop its job** for one that hangs, **Clean it** after a job that stopped, and **Take it away**, which removes the files of IT Factory and its `sudo` rule there. The clusters it made are not touched.

**Until a machine is ready,** step 68 works as before, from this server. With one ready, the line of `nkp-allow.sh` is not needed any more for new clusters.

| If it says | Then |
|---|---|
| The SSH key of … is not the one that was accepted. Stopped: nothing was sent | The VM was made again, or another machine has its address. If you made it again: **Take it away**, then **Add a machine**, and compare the new fingerprint |
| It does not answer | The VM is stopped, or port 22 is closed between IT Factory and it |
| A red line about `sudo` in **Look at it** | The user of step 2 must be in `wheel` (Rocky) or `sudo` (Ubuntu) |
| It reaches neither Prism Central nor the registry | A firewall between the machine and them; the line names the address and the port |
| **Busy**, for more than the time of a cluster | Open the change in **Kubernetes**: its last lines say where it is. On the machine: **Stop its job**, then **Clean it**, which removes the temporary cluster. What was made in Prism Central stays: look at it there |

## Step 72. What the form of a new cluster finds (2.7d)

**Applications, Kubernetes, New NKP cluster** (and the first cluster) now fills most of its fields. Nothing to set up for it; the usual choices make it better.

| It finds | How |
|---|---|
| **The version** | Those whose program is in the library and, for the first cluster, whose images are in the registry. The others are listed with what they miss |
| **The node image** | Read in the Prism Central you chose, with the account that reads: first the images that carry the category **`NKPImage`** with this NKP version as its value, then those whose name says the right Kubernetes, such as `nkp-rocky-9.8-release-cis-1.36.2-20260914011927.qcow2`. The newest one that is on the cluster comes first. With none, the form names the one of the library: send it first ([step 73](#step-73-the-library-a-link-of-nutanix-images-to-prism-central-27d)) |
| **The subnet** | One of this cluster that has a pool of addresses or a DHCP in Network: the nodes take theirs there |
| **The API address and the range of the load balancer** | Fixed addresses **outside** that pool: free in Network, on no VM, in no change that waits. The gateway is never proposed. The check then looks whether something answers there (a ping, the ports 22, 443 and 6443) |

**The usual choices, in Administration, Applications, Kubernetes:** for each cluster, the subnet of the nodes, the fixed addresses kept for NKP (a first and a last one, outside every pool), the container and the project; and how many addresses the load balancer gets, 10 at first. With a line for a cluster, the form proposes from it. A person can still type other values: the check says if they are free.

**Put the category on your images once.** A name only says the Kubernetes version, and two NKP versions can share it. In the form, beside an image found by its name: **Put the category NKPImage: 2.19.0 on it** (admins; the step is shown first, and nothing else changes on the image). Images sent from the library get it by themselves.

| If it says | Then |
|---|---|
| No subnet of this cluster has a pool of addresses or a DHCP in Network | Read Prism Central again (**Network**), or make the pool in **IT operations** |
| … has no 11 free addresses in a row outside its pool | Type them, or give a range in the usual choices |
| The check **Nothing answers there** is red | That address answers: a machine that Network does not know uses it. Take another one, and add this one in Network |
| No image for this version | Send it from the library (step 73), or put the category on the one you have |

## Step 73. The library: a link of Nutanix, images to Prism Central (2.7d)

**1. Fetch with a link of Nutanix.** The Nutanix portal gives, for each file, a link that works for some hours. **That link is a key:** never put it in a chat, an e-mail or a ticket. In **Applications, Software library**, product NKP, **Fetch with a link of Nutanix**: paste the link, the page says the file, its version and until when the link works; add the SHA-256 that the portal shows, then **Fetch**. The server calls `download.nutanix.com` only, over HTTPS, through the proxy of the library ([step 57](#step-57-the-software-library-26g)). The link stays in memory for the time of the download: the library keeps the address without what follows the question mark. One link for each file: the bundle, the program `nkp`, a node image.

**2. Send images to Prism Central.** **Software library, Send images to Prism Central**: tick the ISOs and the disk images, open each Prism Central and tick its clusters. **What will happen** lists every image and every place before anything is written; an image whose name is there already is left as it is. Then **Send**: each Prism Central copies the files from IT Factory itself, and compares their SHA-256. So each Prism Central must trust the CA of IT Factory and reach its address. Each image is a task of its own, in **Running tasks**, then in Activity.

**3. The category.** A disk image of the product NKP whose version is an NKP version, such as 2.19.0, gets the category **`NKPImage: 2.19.0`** in each Prism Central: IT Factory makes the category when it is not there. The form of a new cluster finds the image by it (step 72).

**The account that writes** is the one of IT operations for this Prism Central ([step 50](#step-50-it-operations-25a)); it needs the right to make an image and a category.

| If it says | Then |
|---|---|
| Paste the whole link that the Nutanix portal gives | The link was cut. Copy it again from the portal, with everything after the question mark |
| This link ended on … | Take a new one on the portal |
| … is in the library already, or on its way | Nothing to do |
| Prism Central could not copy the file | It does not trust the CA of IT Factory, or cannot reach it: the task says which |

## Step 74. Files and Object storage (2.7e)

IT Factory reads Nutanix Files and Nutanix Objects **from Prism Central**, with the account that reads (a Viewer is enough), at each reading. **It writes nothing there.**

**1. Read each Prism Central once** after the update: **Administration, Components**, its page, **Read now**. Its line then says, for example, `2 file server(s), 31 shares` and `1 object store(s), 12 buckets`.

**2. Give the menus:** **Administration, Menus and groups**, **Files** and **Object storage** (both hidden at first). **Sees it:** a person gets the shares that name their login or one of their directory groups, or that are open to everybody, and the buckets they own. **Manages:** every share with its rights, its NFS clients and its quotas; every bucket; and **What can this person or group open?**

**3. Applications, Files:** each file server with **its VMs (FSVM)**, the storage card and the client card of each with their subnet and addresses (the storage card is the one on the network of the CVMs; the VMs are those named `NTNX-<file server>-<n>` on its cluster), and its shares: SMB or NFS, access-based enumeration, root squash, who may open it, its size limit, **open to everybody** in amber (a line for Everyone, or an NFS export for every machine), WORM, encryption. **Applications, Object storage:** each store with its buckets: owner, objects, size, object lock, versions, copies to another store.

**4. Who may read and write each bucket** (the bucket policy). Prism Central does not give it: IT Factory asks the store itself, over S3, and only reads (`GetBucketPolicy`).

- In Prism Central, **Objects, Access Keys**: make a key for a user that may read the policies of the buckets, and nothing more if you can.
- In the vault of IT Factory: **New account**, its **user name is the access key**, its **password the secret key**, no approval. Never send this key in a chat or in an e-mail.
- **Applications, Object storage**, under the store: **Who may read and write its buckets**, choose the account, check the S3 endpoint (`https://`, the name of the store, no path), **Save and read**. Its CA must be in **Certificates** ([step 26](#step-26-trust-the-ca-of-a-server-optional)).

Each bucket then says who reads, who writes, in which part of the bucket, **Its owner only** when it has no policy, and **Everyone may read it** in amber. The policies are asked again at each reading of Prism Central. A person who sees the menu gets, beside their own buckets, those whose policy names them or one of their groups.

**What is not read:** the rights of the folders inside a share (NTFS); Prism Central does not give them, and IT Factory does not open the shares. Groups inside groups are not followed: a share that names a group is shown to the people IT Factory knows in that very group.

| If it says | Then |
|---|---|
| No Prism Central gave a file server at its last reading | Read it once (1). No Files on this Prism Central: nothing to do |
| Prism Central did not give the shares of this server | The role of the account that reads does not show Files: give it **Prism Viewer**, or the Files viewer role of your Prism Central |
| Prism Central did not give the buckets of this store | It needs the Objects API 4.1 (a recent Prism Central), or the account may not see them. The store itself is listed |
| A bucket says **Not read: The access key may not do this in this bucket** | This key may not read the policy of that bucket: only its owner, or a user its policy allows, may. The other buckets are read |
| Last reading: … cannot be reached | The S3 endpoint: its name in the DNS, port 443 from the server of IT Factory, its CA in Certificates |

## Step 75. One library for several servers (2.7e)

With two or three servers of IT Factory, the files of the Software library are on the disk of the server that received them: another server lists them and says **It is on the server …**. To have them everywhere, give every server **the same folder**: an NFS export, or a share of Nutanix Files mounted by NFS.

**1. On each server,** mount it at the same place. With `nfs-01.lab.example:/it-factory-library` as the export:

```bash
sudo dnf install -y nfs-utils
sudo mkdir -p /data/library
echo 'nfs-01.lab.example:/it-factory-library /data/library nfs4 rw,hard,noatime,_netdev,context="system_u:object_r:container_file_t:s0" 0 0' | sudo tee -a /etc/fstab
sudo mount /data/library && sudo chown 10001:10001 /data/library
```

**2. On each server,** in `/opt/it-factory/.env`: the folder, no SELinux label from Docker (NFS takes none: the `context=` of the mount gives it), and the word that says it is shared:

```bash
cd /opt/it-factory
sudo sed -i '/^LIBRARY_DIR=/d;/^LIBRARY_LABEL=/d;/^LIBRARY_SHARED=/d' .env
printf 'LIBRARY_DIR=/data/library\nLIBRARY_LABEL=\nLIBRARY_SHARED=yes\n' | sudo tee -a .env
```

**3. Copy what the first server has,** once, before its restart (from its old folder, or from the Docker volume `it-factory_library`):

```bash
sudo rsync -a "$(docker volume inspect -f '{{.Mountpoint}}' it-factory_library)/" /data/library/
```

**4. Restart IT Factory on each server:** `cd /opt/it-factory && sudo docker compose up -d`.

**Check:** on the second server, **Applications, Software library**: a file that the first one received has **Download**, and no **It is on the server**. An upload begun on one server can go on on another.

| If it says | Then |
|---|---|
| Its bytes are not in the shared folder of the library, as … sees it | The folder is not mounted on that server (`findmnt /data/library`), or step 3 was not done |
| The app does not start, `lsetxattr … operation not supported` | `LIBRARY_LABEL=` is missing in `.env` (2) |
| Permission denied in the library | The export squashes the user: it must let uid 10001 write (`chown 10001:10001`, no `all_squash`) |

## Step 76. A file brought with scp (2.7e)

For a file too big for a browser, or one that is already on another machine (an Oracle installer, a patch). The folder is **`inbox`**, inside the folder of the library: `/data/library/inbox` when `.env` has `LIBRARY_DIR=/data/library`.

**1. Find the folder,** on the server, and open the page once so that IT Factory makes it: **Applications, Software library, Take a file brought with scp**.

```bash
cd /opt/it-factory; d=$(grep -s '^LIBRARY_DIR=' .env | cut -d= -f2); echo "${d:-$(docker volume inspect -f '{{.Mountpoint}}' it-factory_library)}/inbox"
```

**2. Copy the file there,** from the machine that has it (here to `/data/library/inbox` of `itf-01.lab.example`):

```bash
scp LINUX.X64_193000_grid_home.zip sysadmin@itf-01.lab.example:/data/library/inbox/
```

**3. Take it:** the same page lists it once scp has ended (30 seconds without a change). Choose it, say what it is (the product, the version and the kind are proposed from its name), paste the **SHA-256 that its vendor gives**, then **Take it into the library**. IT Factory moves it and compares: it is kept, or removed when the SHA-256 differs. Activity: `Library file taken from the inbox`.

| If it says | Then |
|---|---|
| Its name has a space or a character that is refused | Rename it in the inbox: letters, digits, `. _ - + ~ ( )` |
| It is still being copied | Wait for the end of scp, then **Look again** |
| scp: Permission denied | The page was never opened (1), or the folder of the library is the Docker volume: copy with `sudo`, or give the library a folder of its own (`LIBRARY_DIR`) |
| With several servers, the file is not listed | Without a shared library (step 75), copy it to the server whose page you use |

**Files of My Oracle Support** (OPatch, the Release Updates, one-off patches) come this way. **IT Factory does not download them itself:** the new portal of My Oracle Support (end of 2025) no longer gives a download script, and it signs in with a second factor, which a server cannot do for you. Download the patch with your browser, bring it with `scp`, and paste its SHA-256 from the page of the patch. Its name says the rest: `p6880880_190000_Linux-x86-64.zip` is proposed as **OPatch** for Oracle 19c on Linux x86-64, `p37957391_190000_Linux-x86-64.zip` as a **Release update** with its patch number. Correct the product to **Oracle Grid Infrastructure** when the patch is for it. The files of Oracle Software Delivery Cloud still come with its download script (step 57, part 10: **Fetch from Oracle**).

## Step 77. Reset an AD password by IT demand (2.7e)

**Where:** your browser. To turn it on: **Administration, Directories, Passwords**, for admins. To ask: **Requests, IT demands, Forms**, for everyone.

For an account a person cannot sign in with any more: a service account they look after, a test account. Their own password is changed in **My AD password** (2.2). **Nothing is written in Active Directory before the team has read the steps.**

**1. The account that resets, in Active Directory.** One account for this alone, such as `svc-it-factory-reset`, with three rights on each OU where resets are allowed, and nowhere else: Reset Password, write `pwdLastSet`, write `lockoutTime`. The page gives the `dsacls` commands for each OU. Put the account in the vault, without an approval.

**2. Turn it on:** in **Passwords**, choose the account that resets and the OUs for each directory, tick **Reset an AD password, in IT demands**, choose **A manager approves first** or not, the team that resets (the admins when empty) and the expected time. **Check** reads the rights of the account on each OU.

**3. A person asks:** **IT demands, Forms, Reset an AD password**. They type a part of the name, choose the account, say why, and choose where the new password goes: **To me** (shown one time) or **Into the vault** when a vault account has this user name with one password.

| An account is greyed | Because |
|---|---|
| Not in an OU allowed for resets | Add its OU in step 2, or reset it by hand |
| In a protected group | Domain Admins and the other groups AD protects (`adminCount`): a delegated reset never applies to them. By hand, in AD |

**4. The team resets:** the demand shows **Before the reset** (the OU, no protected group, locked or not, the right of the account, the server it goes to: the PDC emulator first), then **What IT Factory writes in Active Directory**, line by line. **Reset the password** does it. IT Factory makes the password itself, to the rules of the domain: nobody chooses it, and nobody of the team sees it.

**5. The person who asked** opens the demand: **Show the new password**, **one time**. It is then removed from IT Factory. Not shown within 24 hours, it is gone: a new demand gives another one. Into the vault, nobody sees it.

Activity and syslog: `IT demand sent`, `AD password reset` (with the server and the account that did it), `AD password not reset`, `Reset password shown`, `Password changed` for the vault. Never the password.

| If it says | Then |
|---|---|
| … lacks the right there | Run the `dsacls` command of **Passwords** for this OU, then **Check** |
| The directory refused … or its password | The password of the account that resets changed in AD: correct it in the vault |
| … cannot be reached at the moment. Nothing was changed | LDAPS (636) from the server to a domain controller |
| The new password is gone | It was shown already, or 24 hours passed: ask again |

**Tried in my workspace:** the whole path in a browser, wide and on a phone, with the directory played by the tests (a person asks, an admin reads the steps and resets, the person sees the password one time). **Never tried on a real Active Directory:** the reset itself (`adpw.reset`, written for 2.2) has only run against a played directory. Try it first on a test account of a test OU.

**Not in 2.7e:** the rotation of the vault accounts in AD (every 30, 60 or 90 days, with the applications that use each account). Its box stays hidden.

**Check:** after a reset, `Get-ADUser svc-backup -Properties pwdLastSet,LockedOut` on a domain controller shows `pwdLastSet` at 0 when **must be changed at the next logon** was asked, and `LockedOut` False.

## Step 78. The passwords of Prism, reading only (2.7e)

**Where:** your browser, **Administration, Infrastructure, Passwords of Prism**. For admins.

What each Prism Central says of its own accounts, read with the reading of the Prism Central (Components, **Read now**): the admin of the Prism Central and of each cluster, `nutanix` on the CVMs, the users of the AHV hosts, the IPMI. For each: when its password was changed, when it ends, whether it is still **the password Nutanix ships**, and for an admin the vault account kept for it (user name `admin`, **For** `Prism Central pc-1` or `Prism Element cluster-a`), or **Not in the vault**.

**No password is read, and none is changed.** The list comes from one call of Prism Central (clustermgmt, `system-user-passwords`), with the account that reads.

| The page says | Then |
|---|---|
| This Prism Central did not give its system users | Its API has no such list, or the account that reads may not see it. Tell me the version of your Prism Central: `docker compose exec api python -m itfactory prism-check` |
| Password of Nutanix | Change it in Prism today: it is the first thing an attacker tries |
| Ends in … days, in amber | Within 14 days. The admin of a Prism Central is also a Linux account there: it ends by itself |
| Not in the vault | **Vault, Add**: user name `admin`, **For** the Prism Central or the cluster |

**Not in 2.7e: the change itself.** You asked for the admin passwords to be changed by IT Factory on a schedule, with the vault updated (24 December). It is not built: it writes the admin password of a Prism Central or of a cluster, with a call that was never tried, on an API whose version on your Prism Central is not known. A change that fails halfway can lock the admin out of a cluster. This page is its first part: once it has shown what your Prism Central answers, the change comes by hand first (one account, its steps shown, the new password saved in the vault before Prism is asked, then a sign-in with it), then on a schedule.

**Tried in my workspace:** with the stand-in Prism Central of the tests, in a browser, wide and on a phone. **Never tried on a real Prism Central.**

**Check:** the page lists `admin` of your Prism Central with a date of change you recognise.

# Part 2. Testing

## Test 1. Automated tests

**Where:** the server, in `/opt/it-factory`. It uses its own empty database: your IT Factory is not touched.

```bash
cd /opt/it-factory
sudo docker compose -f docker-compose.test.yml run --rm test
sudo docker compose -f docker-compose.test.yml down -v
```

**Expected:** `2265 passed, 5 skipped`. 4 of the skipped need a real Active Directory: they ran against a Samba domain controller in my workspace (`ITF_TEST_SAMBA`). The fifth needs Keepalived, as on the server: it ran in my workspace with Keepalived 2.2.8. If the test container cannot reach the Debian mirror to install Git and ssh-keygen, the tests of the updater and of the signing key are skipped too: they need them. GitLab and GitHub also run these tests by themselves at each push, when a runner is available.

From 1.9, GitLab and GitHub first check the code quality: `ruff check .` for Python (rules in `ruff.toml`: errors, likely bugs, security, docstrings) and, in `frontend`, `npm run lint` (ESLint) and `npm run format` (Prettier). To run them on your PC, in the folder of the code:

```bash
pip install --user ruff==0.16.9 && ruff check .
cd frontend && npm ci && npm run lint && npm run format && npm test
```

`npm test` (2.2) runs the demo with no server, as it opens from a folder on Windows, Linux and macOS, and from IT Factory.

## Test 2. The installation

```bash
sudo bash scripts/check.sh
```

**Expected:** `Everything is fine.` It checks the key, the containers, HTTPS, the redirection, and the database's network: nothing outside reaches it, it is only on an internal network, alone with IT Factory, and it cannot connect out, not even to the server. With Restore to any minute on (step 52), an INFO line names its one way out: its bucket.

## Test 3. What people see

You need two accounts: yours, in `GG-ITFactory-Admins`, and a test one in `GG-ITFactory-Users`. Use two browsers.

| # | Do this | You must see |
|---|---|---|
| 1 | Sign in with the test user | No **Administration** in the menu |
| 2 | Sign in with someone who is in neither group | Refused, with the reason |
| 3 | Admin: add a server in **Environments**, then an account in the **Vault** that uses it | The account, with its server |
| 4 | User: search for that account by its name, by the server's name, then by its IP address | Found the three times |
| 5 | User: press **Show**, then **Copy password** | The password. It hides after 30 seconds |
| 6 | Admin: open **Administration, Activity** | `Password shown` and `Password copied`, with the user's name and IP address |
| 7 | Admin: add an account with **Admins only** | The user cannot see it, even by searching its name |
| 8 | User: save a password in **My secrets** | The admin does not see it anywhere |
| 9 | Admin: **Administration, Network**, create a subnet for everyone. User: take an address in it | The address is **Yours** |
| 10 | Another user: try to take the same address | Refused |
| 11 | User: request a certificate. Admin: reject it with a reason | The user sees the reason |
| 12 | Admin: turn on **Maintenance**, "Look, but not change anything" | The user sees a banner, and cannot save |
| 13 | Enter a wrong password five times with the test user | A 15 minute pause. Active Directory may lock the account too, if its own limit is five or less |
| 14 | Admin: **Export**, download the spreadsheet | Opens in Excel, with the users and their groups |
| 15 | Admin: **Administration, Components**. Add a network, then a cluster that depends on it | Both are on the **Dependency map**, joined by a line |
| 16 | User: open the **Dependency map** and click the network | `1 stops`. There is no button to add a component |
| 17 | Admin: edit the cluster, choose **Admins only** | The cluster is gone from the user's map |
| 18 | Admin: in an account, **Some teams**, a team the test user is not in | The user no longer sees the account |
| 19 | Admin: an account with **People must ask**. User: **Ask for access** | The user waits; the admin sees a badge on **Approvals** |
| 20 | Admin: **Approve**. User: **Show** | The password opens. The admin sees "… saw this password. Change it." until it is changed |
| 21 | User: **Projects, Ask for a project**. Admin: approve it in **Approvals** | The project appears, owned by the user, with its history |
| 22 | User: in the project, add a link and a file, then **Give to someone else** | The user still sees the project, but can no longer change it, unless they are in the team it was given to |
| 23 | Admin: **Network**, a subnet with servers, **Scan now** | The servers that answer are listed, with the ports that answered |
| 24 | User: **Ask for a project** with an objective, a Lucidchart link and a PDF. Admin: approve it | The project has the objective, the link (shown as Lucidchart) and the PDF |
| 25 | Manager: open the project, **Mark as critical**. User (its owner): **Ask to change the due date**. Another manager: approve it in **Approvals** | The new due date, and in the history who asked and which manager approved. An admin who is not a manager has no **Mark as critical** |
| 26 | Admin: a cluster that needs 2 of its 3 CVMs, as in Step 11. On the **Dependency map**, unfold it, click one node, then Shift+click a second node | One node: the cluster is **Limited**. Two nodes: the cluster **Stops**, and what runs on it |
| 27 | User: on the map, Ctrl+click a component. Then select a component, **Focus**, and open **Open this view in a new tab** in a private window | Its page opens in a new tab. The private window asks to sign in, then shows the same focused view |
| 28 | Admin: **Administration, Component types**, rename `Switch` to `Leaf switch` | Every switch says `Leaf switch`, in **Components** and on the map |
| 29 | Admin: **Administration, Categories**, **Add the usual ones**. In **Environments**, add a category to a server | A menu of main categories; pointing at one shows its categories |
| 30 | Admin: once [the updater is installed](#install-updates-from-the-browser), **Maintenance, Updates**, choose the unsigned `it-factory-1.5b-update.bundle` | `It is not an IT Factory update`, and nothing changes |
| 31 | Admin: **Administration, Components, New cluster**, Nutanix AHV, 3 nodes, as in [Step 15](#step-15-new-cluster-optional). On the Nodes step, type an address of the DHCP range | Red: `In the DHCP range of …`, and **Next** says what to fix |
| 32 | Admin: finish and **Create** | The cluster's page, each address with what it is for. In **Network**, the addresses are taken, such as `Cluster virtual IP, ahv-dr` |
| 33 | User: **Environments** | One row for the cluster, `3 nodes, 3 CVMs`. Select it: its nodes and CVMs are listed. There is no **New cluster** for a user |
| 34 | Admin: **New cluster**, Kubernetes, **Download the template for Kubernetes**, then **Upload a CSV file** with it | The form opens on **Check and create**, filled, with no line ignored |
| 35 | Admin: **General settings, Sign-in**, **Phone code (MFA)**: **Admins**, **Save settings**. Sign out, sign in | **Set up your phone code** with a picture. After the 6 digits, 10 recovery codes, once |
| 36 | Sign out, sign in, **Use a recovery code instead** | Signed in. **Phone code** under your name says `9 of 10` |
| 37 | User: sign in | No code asked. **Phone code** lets the user turn it on and off |
| 38 | Admin: **Logs and monitoring**, syslog to your server, **Send a test message** | `Test message delivered to …` and the line on the server |
| 39 | Admin: **Publish the numbers for Prometheus**, **Make a token**, then on the server `read -rsp "Token: " TOKEN; curl -sk -H "Authorization: Bearer $TOKEN" https://it-factory.myhomelab.local/metrics \| head` | Lines starting with `itfactory_`. Without the token: `401` |
| 40 | Admin: **Network**, a scanned subnet, **Make a cluster from this scan** | The rows to sort, **Open in New cluster** fills the form |
| 41 | Admin: **General settings, Sign-in page**, **My picture** with an SVG file renamed `.png` | `… is not a PNG, JPEG or WebP picture` (the browser), or the same from the server |
| 42 | Admin: a JPEG photo, a logo, a notice, **People must accept the notice before they sign in**, **Save settings**. Sign out | The picture and the logo; after the password, the notice on a page of its own, once (2.5d) |
| 43 | Admin: on the server, `curl -sk https://it-factory.myhomelab.local/look/pic \| strings \| grep -ci exif` | `0`: the photo details were removed |
| 44 | Admin: **VPCs and overlay**, a No-NAT VPC with the range of a subnet of **Network** | `… overlaps … of the physical network, and this VPC is routed.`, and **Save** stays grey |
| 45 | Admin: **Licences, Add a licence**, **Windows Server 2022 Standard**, a serial number, quantity 1, with two servers in `w2k22ServerStd` | `There are 2 servers in w2k22ServerStd, more than the 1 bought.` After **Save**, the list shows only the last 5 characters and **2 servers, 1 bought** |
| 46 | Admin: **Show** on that licence, then **Activity** | The serial number; **Activity** says `Licence serial shown` |
| 47 | User: open `https://it-factory.myhomelab.local/#Licences` | The vault: there is no **Licences** for a user |
| 48 | Admin: **Cluster booking, Clusters**, tick **Can be booked** for one AHV cluster. User: **Cluster booking, Book a cluster**, that cluster, from tomorrow for 3 days, a justification of a sentence, **Book** | `Booked`, and the booking is in the calendar |
| 49 | The same admin: **Book a cluster**, the same cluster, dates that cross the user's booking | `These dates cross another booking: your booking will wait for an admin.` After **Ask an admin**: `Waiting for an admin`, and no **Approve** button on one's own booking |
| 50 | A second admin: **Cluster booking, To answer**, open it, **Approve**; then **Activity** | `Nothing to answer.`; **Activity** says `Cluster booking approved` |
| 51 | User: open `https://it-factory.myhomelab.local/#Bookings` | No **To answer** and no **Clusters** tab for a user |
| 52 | Admin: **Administration, Network**, **Scan all the subnets now** | `Scan of N subnets started`; each row says `Scanning, …%`, then `Scanned just now` |
| 53 | Admin: tick **Scan the subnets by themselves**, every `1` hour, **Save automatic scans**; wait for the next hour | `Next automatic scan: …`. After it: `Scanned … ago, automatically`, and in **Activity** `Address answers` or `Address silent` for what changed |
| 54 | Admin: a cluster's page, **Network of the nodes**. Type, for the second node, the port of the first one | Red: `… is used twice here`, and Save stays grey. Put it back, change a bond mode: **Save 1 change**, and the change is in **Activity** |
| 55 | Admin: **Edit** the cluster, **How to access its parts**, Every CVM, **Add SCP as nutanix**, **Save component**. Open a CVM | Every CVM has **SCP** with its command `scp FILE nutanix@<cvm>:` |
| 56 | Admin: **Administration, Categories**, a category used by more than four servers, **+** | A table of all of them. Click **IP address** to sort, type in **Filter**; Escape closes it |
| 57 | Admin: **Network**, a subnet scanned, **Make a cluster from this scan**, tick **Replace the components already on these addresses**, pick them, then on **Check and create** type the name asked | Create stays grey until the name is typed. After: the old components are gone, what depended on them depends on the new ones |
| 58 | Admin: a cluster's page, **Edit the whole cluster**. Change the address of a node, remove the last node with **Remove with its CVM**, go to **Check and save** | **What changes** lists `… AHV host: old → new` and the two parts removed; **Save** stays grey until the cluster name is typed |
| 59 | Admin: save, then open the node in **Network** and **Environments** | The new address is taken for the node, the old one is free, its row in Environments has the new address; the removed node is gone from the map |
| 60 | Admin: **Components**, edit a Prism Central | **How it is connected: Network cards in subnets**, one card per address, in its subnet. Its page lists **Network cards** |
| 61 | Anyone: **Text size and font** under your name, **Atkinson Hyperlegible** and **125 %**, **Save**, then sign in on another PC | The whole page is larger in that font, on both PCs; others are not changed |
| 62 | Anyone: on any table, drag the right edge of a column title; reload the page | The column keeps its new width. Double-click the edge: the usual widths |
| 63 | Admin: **Export**, untick Users and groups, **Subnets and VLANs**, click **VLAN**, type `10.68` in **Show only the rows with**, **Download for Excel** | Sorted by VLAN; only the matching rows in the file, and the **About** sheet names the filter |
| 64 | Admin: **Environments**, a server with an account, the ✕ next to the account | The account no longer works on that server; it is still in the vault |
| 65 | Admin: edit a cluster, **How to access its parts**, Every CVM, **Add Prism over HTTPS** | The preview reads `https://<cvm>:9440/ as admin`; **Path, optional** is empty. The CVM's page shows `user admin` next to Prism |
| 66 | Admin: **Components**, **Edit** on a cluster | **Edit the whole cluster** opens, with **Edit the cluster alone** at the top; a node or a CVM opens its own form |
| 67 | Admin: **Edit the cluster alone** | **Network** shows the vswitches of its nodes and their ports, and **Network of the nodes**; no network cards |
| 68 | Admin: **Components**, **Edit** a node of a Nutanix cluster | **Bond** lists active-backup (default, recommended), balance-slb and balance-tcp with LACP, with **OVS bridge br0, its uplink bond br0-up** under it. Its page shows **vs0 (OVS bridge br0)** |
| 69 | Anyone: open a CVM of a Nutanix cluster | **Network cards** shows **eth1 → Nutanix internal 192.168.5.0/24, on virbr0**, 192.168.5.2 and 192.168.5.254 |
| 70 | Admin: edit a virtual machine, **Network cards in subnets**, **VLANs: Trunk**, tick a subnet, type `200-202` in **VLANs that are not in Network**, **Save** | Its page shows **Trunk, also tagged:** the subnet and VLAN 200, 201, 202. A trunk with nothing ticked or typed cannot be saved |
| 71 | Admin: edit a Prism Central, **Versions**, **Add Prism Central**, type its version, **Save**; then **Components**, **Versions in use** | The **Versions** column shows it; Versions in use lists each version with the components on it, **Newest here** and **Behind …** |
| 72 | Admin: a Nutanix cluster's page, **Edit**, **Next** | **Network of each node** with the vswitch, its bond mode and the switch of each NIC, then **Ports of each node** with the port of each node as saved |
| 73 | Admin: change the switch of eth1, and one port, **Next** to **Check and save** | `Network of every node: …` and one line per port changed; after **Save**, the cluster's page **Depends on** lists the switches now used, and no longer the one left |
| 74 | Admin: the same form, step **Cluster** | In **It depends on**, the switches are ticked by the network of the nodes and greyed; a switch no node uses says `not used by the nodes` |
| 75 | Admin: **Groups and rights**, give **Manager** to a group; **Teams**, make `Network team`; **IT demand forms**, **New subnet** (an example) | The designer opens as a **Draft**: Elements, Lists from IT Factory, the form, and the settings of the field you click |
| 76 | Admin: drag **Yes or no** onto the form, set its label, **Rules**, **An answer is needed**; **Approval and team**, **Answered by** `Network team`; **Publish in IT demands** | **Published**; the list of forms says **Network team**, after a manager |
| 77 | User: **IT demands**, **New subnet**, **Send the demand** without filling it | **Some answers are needed**, each missing answer marked in place |
| 78 | User: fill it (two rows in **Firewall openings**), **Send the demand** | `DEM-0001 · New subnet`, **Waiting for a manager**, the steps Sent, Manager approves, Network team, Done |
| 79 | Manager (not the one who asked): **IT demands** has a badge; **To approve**, open it, **Approve** | **Waiting for the team**; the person who asked cannot approve their own |
| 80 | Team member: **To answer**, **Take it**, write a message, write what was done, **Mark done** | The person sees **Done**, **Answer of Network team** and the message; **Activity** lists each step |
| 81 | User: a list where people can type, type a new choice and send; admin: **IT demand forms** | **New choices people typed**; **Keep it** adds it to the list |
| 82 | Admin: the vault, an account with the Viewer role of Prism, no approval; a Prism Central's form, **Versions from Prism**, **Save and read now** | **Last read** with the number of clusters, nodes and LCM items, and what changed; the clusters, nodes and CVMs get their versions, **from Prism** |
| 83 | Admin: a wrong password in the vault for that account, **Read now** | `Prism refused the user name or the password.` in place, and **Versions not read from Prism** in Activity |
| 84 | Admin: **General settings**, **Address of IT Factory (FQDN)**, a new name, **Change the address** | The green box: the new address, a new self-signed certificate, what is left to do outside IT Factory |
| 85 | Admin: **Updates**, upload a file that is not a signed bundle | The refusal stays on the page, in red, with the reason |
| 86 | Admin: **Components**, **Add**, a Prism Central with its FQDN and address, **List it in Environments too** ticked, **Save** | **Environments** lists it, in its environment, ready for its accounts |
| 87 | Admin: **Components**, pc-anna **RBAC settings: Admins only**, listed in Environments. User: **Environments** | pc-anna is not in the user's list; the admin still sees it |
| 88 | Admin: **Certificates**, **Trust the CA of a server**, type `pc-anna.emeagso2026.local:9440`, **Look at its certificates** | Its certificate and the CA sent with it, each with who signed it, its end date and its SHA-256 fingerprint; **IT Factory trusts …** or why not; the missing root named in a yellow box |
| 89 | Admin: compare the fingerprint with `openssl x509 -in SUBCA2026.cer -noout -fingerprint -sha256`, then **Publish as CA** | The row says **Published**, the page says **IT Factory trusts pc-anna…**; **Published certificates** lists the CA; **Activity**: *Certificate published*, read from pc-anna, with its fingerprint |
| 90 | Admin: a Prism Central whose certificate is not trusted, **Versions from Prism**, **Read now**, then **Look at its certificates** | **Certificates** opens on that address, already read. A user cannot read a server nor publish (403) |
| 91 | Admin: the vault, `svc-automation` without approval; **IT demand forms**, **New subnet**, tab **Automation**, tick **Run actions…**, **Paste a curl command** from Prism Central's API explorer, **Read it into this step** | Method, address, path and body filled; `NTNX-Request-Id` becomes `{{demand.uuid}}`; the Authorization header is not kept |
| 92 | Admin: the account, `{{env}}` in the body, a second step **A call written by hand, a pasted curl, or a webhook** (a POST to a webhook of your chat, with **No sign-in**), **By itself**, **Mark the demand done…**; **Preview**, fill it, then **Show the calls…** | Each call as it would be sent, with your answers; nothing reaches Prism or the webhook |
| 93 | Admin: **Publish**. User: send a demand. Manager: open it | **Automation** lists what it will call; after **Approve**, the page follows the run: ✓ for each step, then **Done** |
| 94 | Team member: open the run, **What was sent and what came back** | The call and the answer, with the password masked; the person who asked sees only the results |
| 95 | Admin: a form with **The team presses Run** and a wrong address; team member: **Run the automation** | **Failed** with the reason, the next steps **Not run**, **Run again** (click twice) |
| 96 | Admin: **Maintenance, Replication** | **Copies of IT Factory on this database**: this server, running, version 2.0; the streaming replica and the standby from backups, with their state |
| 97 | Admin: **Encrypted export to S3**, your Objects bucket and keys, an export password, **Save**, **Test the bucket**, **Export now**, **List the exports** | `The bucket works`; the export listed; the keys are never shown again (**Kept**); **Activity**: `Export sent to S3` |
| 98 | Server: `sudo docker compose exec app python -m itfactory s3-list`, then `s3-get` of one export and `restore … --replace` on a test server with the same master key | The content of server A, after typing the export password |
| 99 | Servers A and B: 5.2 or 5.3; then on B `sudo bash scripts/check.sh` | `this server receives the changes of server A` (5.3) or `a copy of server A came in the last 25 hours` (5.2); on A, the Replication page shows server B |
| 100 | A clone of server B, cut off from A: `sudo bash scripts/standby.sh failover` | IT Factory starts on the clone with the data of A; sign in with the emergency account and open one password |
| 101 | Admin: a Prism Central read with its Viewer account (Step 24), then **Network**, **Compare with Prism** | Its VLAN subnets that Network lacks, each **New**, **Adds a name**, **VLAN only** or **Check first**; no VPC subnet |
| 102 | Tick them, **Add** | **Subnets by VLAN** shows each VLAN, its subnets, and each cluster's name for them; **Compare with Prism** says nothing to add; Activity: `Subnets added from Prism` |
| 103 | User: **Network, VMs**, a cluster, then **Project**, then a search on an address | The VMs of that cluster with owner and project; only the VM with that address |
| 104 | Open a Nutanix cluster's page | **Capacity and storage**: CPU, memory, storage with their usage, the VMs, the containers, the volume groups; **See its VMs in Network** |
| 105 | **Dependency map** | **By levels**: Nutanix Central if any, the Prism Centrals framed by region, the clusters, **+N more** in a narrow window, the others by type, the fabrics |
| 106 | Click a Prism Central, then a cluster, then a CVM | All its clusters; then its CVMs and fabric; then its node, the port of each card, and what one switch down does |
| 107 | User: **Network, VPC traffic**, each of the four flows, on a NAT and a No-NAT VPC | Each step with its addresses; admin unticks **Users see VPC traffic in Network**: the user no longer has the tab |
| 108 | User: a component whose row in Environments has an account the user may see: **User name**, then **Password**, paste each | The account name, then its password; after 30 seconds the clipboard is empty; Activity: `Password copied` |
| 109 | Admin: **Administration, Network, Free subnets**, tick two subnets, **Mark as free**; one of them, **Where it works**, **Stretched across sites (two to four)**, **Add a site**, a region and a cluster for each of the three sites, **Save** | **Free subnets left** counts them; the stretched one says `Stretched: …, … and …`. **Add a site** is gone at four sites. A user cannot take an address in a free subnet |
| 110 | Admin: **Ask for a subnet, in IT demands**, **Offer it to everyone**, the Network team, the **Account** that creates subnets, **Save**. User: **IT demands**, **Ask for a subnet**, **Stretched across sites**, the same three regions, a cluster on each site, 40 machines | **Today** says how many free stretched subnets fit; there is no VLAN or range field |
| 111 | Manager: approve it. Team member: open it | **Subnet to give**: the free stretched subnets that fit, the smallest first; the one-site ones only under **Choose another free subnet by hand** |
| 112 | Team member: **Give** the first one | The demand is **Done** with its VLAN, range and gateway; in **Free subnets** it is **Given** with the demand's number; **Release** puts it back once nothing uses it |
| 113 | Before giving: **Create it in Prism on** | The three clusters, ticked, each with its region and Prism Central; **Pool, from** and **to** filled; the button names the clusters |
| 114 | After giving: **In Prism**, on the demand; then in each Prism Central, **Subnets** | **Created** on each cluster (or **Not created** with Prism's reason, and **Create in Prism again**); the subnet is in Prism with the VLAN, the pool and the DNS |
| 115 | 2.3a. Admin who is not a maintenance admin: open `#Updates` in the address | *This page is for maintenance admins*; no **Maintenance** in the menu; Activity: `Maintenance page refused` |
| 116 | Maintenance admin (step 35): **Maintenance** in the menu | The teal view, in three groups: **Servers**, **Data**, **Safety**; **Administration** goes back |
| 117 | Admin: **Network**, a subnet, **Scan now**; then **Running tasks** at the bottom right | The scan with its progress, its server, the time left; **Stop after this step** stops it after the address under way |
| 118 | Maintenance admin: **Add-ons**, Flow logs, a sender not ticked sends lines | It is under **Refused senders**, with its count; **Allow** moves it to the senders |
| 119 | Admin: **Logs and monitoring** | **Servers**: the server with CPU, memory, disks, its containers and the database, the last hour drawn; **Jobs**: running, queued, done and failed in 24 hours |
| 120 | Admin: **Administration, DNS**, a namespace, **Test it** | Each server answers for the domain, or says why not; a public address such as 8.8.8.8 is refused |
| 121 | **Dependency map**, **Open a VM**, a VM with traffic | The VMs it talks to grouped by application, with a count a day; its cards under it; clicking it shows its disks, cards, volume groups and protection |
| 122 | Admin: **Administration, Places and links**, **Make them from the Prism Central regions**, then **Save the places and lines** (2.3c) | **Dependency map**, **The whole company**: your regions, sites and lines; a click goes down a level, **Back** goes up |
| 123 | Test user: **Dependency map**, **The whole company**, a site with VMs of another team | Their boxes are locked and say only their kind; no rack, no port; **Go to** finds nothing of theirs |
| 124 | Test user who owns a VM in Prism Central: **Disaster recovery**, **Ask for a recovery plan**, then **Check and send**, **Send for approval** | *Waiting for an admin*. The same person cannot approve it; an admin's **Approve and write** writes it in Prism Central, and the plan shows in **Recovery plans** |
| 125 | A person whose only group has the right **Business**: sign in, then type `#Vault` after the address | Only the **Business view**; every other page goes back to it, and the server answers 403 to any other address |
| 126 | Maintenance admin with a phone code: **Break-glass export**, two accounts, **Make the file**; open the file on a PC with no network, first with a wrong password | With the wrong password: *Wrong password, or the file is damaged. Nothing is shown.* With the right one: the two accounts and their passwords; **Activity**: `Break-glass file made`, with the names only |
| 127 | Test user: **Check a file**, in the main menu (from 2.5a), paste `deploy/cloud-init/it-factory-server.yaml` | One error only: the lab password in clear (`plain_text_passwd`), with its line |
| 128 | Admin: **IT demand forms**, **New form from a sample**, a curl command from Prism Central's API explorer | **Preview and dry run** says *The call sent equals the sample*; **Open it in the editor** gives a draft with its fields and one step |
| 129 | Admin: **Security**, **Go to** a VM of a Prism Central with Flow policies (2.4a) | Its rules in and out, each line with its ports and policy; **Anything else** says blocked, allowed for now or open |
| 130 | Test user who owns a VM in Prism Central: **Security** | Only the rules that touch their VMs; another team's end is a locked box with its kind and team |
| 131 | Maintenance admin, after [step 44](#step-44-the-vault-key-and-the-key-shares-24b): **Maintenance, Keys** (2.4b) | The vault key **In use since** today, and `0` values still sealed with the master key |
| 132 | Admin: **Security**, **Sources and changes**, **Add a Kubernetes cluster**, the YAML applied and the token pasted as in [step 46](#step-46-kubernetes-in-security-24c), **Test it** (2.4c) | `Read-only: good`. **Add it**: the cluster with its namespaces, pods and NetworkPolicies; on the Map, **Go to** a namespace draws its policies, or says it is open |
| 133 | Admin: **Administration, Clouds**, **Add a cloud account** on a cloud site, then put a subnet of Network in it | **Dependency map**, that site: **Cloud accounts** with the subnet inside |
| 134 | Test user: **My secrets**, **Add a kubeconfig**, then open it | Its clusters and contexts; the keys are dots until **Show the key**; Activity says `Kubeconfig shown, keys hidden` |
| 135 | Admin, after the YAML of [step 49](#step-49-kubernetes-inside-the-dependency-map-24d) and **Read now**: **Dependency map**, **The whole company**, **Go to** the cluster (2.4d) | **Nodes**: each node on its VM and AHV host, its switch ports, CPU and memory; **Storage (CSI)** and **Network (CNI)** below |
| 136 | Admin: **Namespaces**, click a namespace, **Its team**: the team of the test user | The namespace says that team; Activity: `Namespace given to a team` |
| 137 | Test user of that team: **Dependency map**, **The whole company**, **Go to** the namespace | Its workloads and pods, the lines in and out; in **Namespaces**, the namespaces of other teams are locked boxes; no **Nodes** button |
| 138 | Admin: **Administration**, then **Network** in the menu (2.5a) | It opens on **Subnets and VLANs**, **DNS**, **VPCs and overlay**. A click on another group closes it |
| 139 | Admin, after [step 50](#step-50-it-operations-25a): **IT operations, Settings**, **Test it** | Each Prism Central: `Signs in, and every part answers`, and the version of its API |
| 140 | Admin: **New subnet** `itf-test` on one cluster, a free VLAN, **Create** | The steps, then **Written**. Prism Central and **Network** show it. **Activity**: `Prism Central step written` |
| 141 | Admin: **Delete**, **Subnet**, `itf-test`, why, its name, **Delete it now** | It is gone in Prism Central. **Create it again** on the change makes the same one |
| 142 | Admin: **Settings**, **Another admin approves** for one environment; then **Delete** in it | The change waits. The same admin cannot approve it; another one sees the number beside **IT operations** and approves |
| 143 | Test user who owns a VM: **IT demands**, **A security policy for my application** (ticked in Settings) | Only their own VMs. A manager approves, an admin presses **Open it in IT operations**: the form is filled in. Once written, the demand is **Done** |
| 144 | Admin: **First start**, add a Prism Central with a read-only account, **Add what the readings find** ticked (2.5a) | The lines `Added: …`: its clusters with their nodes and CVMs, its switches, its subnets and its VPCs. They are in **Components**, **Network** and **VPCs and overlay** |
| 145 | Admin: the same with a vCenter | Its clusters with their ESXi hosts, its switches and its subnets. The step says it was read |
| 146 | Admin: delete a subnet that came with it, then open the Prism Central, **Edit**, **Read now** | The subnet does not come back, and nothing else changes |
| 147 | Admin: **Edit** a Prism Central, then a component of the type **Database service** | No NDB section on the first, the section on the second |
| 148 | Admin: **Administration, Components, Add a component**, type **Prism Central** or **vCenter**, its address, the read-only account, **Save component** (2.5a) | It is read at once: its version and those of its clusters, nodes, CVMs or ESXi hosts are in **Versions** |
| 149 | Admin: **Places and links**, **Where components are**: a node, a CVM, a VM | Racks and units for the node only. The CVM says **On** its node, the VM its cluster |
| 150 | **Backup and replication**, **Details** under a policy | Each VM, its last copy, its age at the reading, the longest it may be |
| 151 | Admin: **Administration, Components, List** | One line for each cluster. **Show its parts** opens one. The search finds a node |
| 152 | **Dependency map, Start order** | Power, network, nodes, CVMs, clusters, then the rest. No node in the step of the switches |
| 153 | Admin: **Administration, Components**, the name of a component, **Edit**, **Save component**, then **Back to Components** | You are back in the list, in Administration |
| 154 | Admin who owns a VM: **Disaster recovery**, **My applications**, **Ask for a recovery plan**, **Check** (2.5c) | Where no approval is asked: **Write it in Prism Central**, then each step under **Requests**. With **Another admin approves** on its environment ([step 50](#step-50-it-operations-25a), 50.2): **Send for approval**, and who can approve |
| 155 | Admin: **Administration, Components** (2.5c), when a Prism Central or a vCenter was set before 2.5a | A note names them. **Turn it on and read now**: their clusters, hosts and subnets come, and the note is gone |
| 156 | Admin: the page of a node of an AHV cluster | **Nutanix** and **AHV** under its name. Take **AHV** off, then **Read now** on its Prism Central: it does not come back |
| 157 | Admin: **Administration, DNS**, **Add a DNS server**, its address, **Save** | `In Environments: …`, and its line in **Environments** with the category **DNS** |
| 158 | Admin: scan the subnet of a domain controller | Its line in **Environments** with the category **Directory** (and **DNS** when it answers on 53) |
| 159 | Admin: **Certificates**, **Trust the CA of a server**, the address of a vCenter whose CA is not published | A green box with its certificate authority and its fingerprint. **Trust it**: `IT Factory trusts …` |
| 160 | **Dependency map**, **The whole company**, with a component that has no place | It is in **Alien world**. Give it a site in **Places and links**: it is gone from there |
| 161 | On a test server only: `sudo bash scripts/clean.sh --dry-run` | What would go, what would stay, and `Dry run: nothing was changed.` |
| 162 | Admin: **Administration, Components**, a Prism Central, **Read now**, then its page (2.5d) | **What the last reading gave**: `Every list is complete`, and the number of each list. Compare the VMs and the subnets with Prism Central |
| 163 | The page of a Nutanix cluster, **Volume groups** | Each one with its size and who uses it: a VM, an iSCSI client, a volume of Kubernetes, a database of NDB, or **Not used** |
| 164 | Admin: **IT operations, Clean up** | What nothing uses, on every Prism Central, each line with its reason. Tick one: what IT Factory would write, then **Cancel** |
| 165 | Admin: **Administration, Network, Subnets and VLANs**, tick a subnet that VMs use, **Delete** | It asks where. On the cluster of those VMs it is refused, with their names |
| 166 | Admin: **IT operations, New subnet** | The virtual switches of every cluster at once; **In one click**, such as `vs1 on 3 clusters`, ticks them; a VLAN above 4094 is refused under its field |
| 167 | Admin, only if you use it: **IT operations, Settings**, **The account that writes in vCenter**, **Test it** | `Signs in, and may create and delete port groups`, or the privilege that is missing |
| 168 | **Storage** | Each Prism Central, its clusters, their containers. A press on a container opens its VMs |
| 169 | **Dependency map**, a cluster in the middle | Its Prism Central on its left, its VMs on its right |
| 170 | The page of an NDB server, then **Go to** with the name of a database | Each DB server with its VM; Go to finds the VM of that database |
| 171 | The page of a VM with Nutanix Guest Tools or VMware Tools | Its system as tags, such as **Linux** and **Rocky Linux 9** |
| 172 | Admin: **General settings, Sign-in page**, tick **People must accept the notice before they sign in**, **Save settings**; sign out and in, twice | The first time, the notice on a page of its own. The second time, nothing is asked |
| 173 | Admin: **Administration, Components** (2.5e) | Two cards, **Management** and **Application**, each with its number. A Prism Central opens on its clusters, a Nutanix cluster on its CVMs, a CVM on its host |
| 174 | Admin: the page of an NDB, **Read now** first | **How it is built** with its VMs, then the databases it deployed. **Change it** if a VM is missing or wrong |
| 175 | Admin: **Components**, **Application** | The databases of NDB by engine, with their version and their DB servers; the applications; the namespaces of Kubernetes |
| 176 | **Dependency map**, **Application**, a database | Runs on, DB servers, the database, who needs it; below, **Managed by** with its NDB and its Prism Central |
| 177 | Admin: the page of a database, **Edit**, **Team**, **Save component**; then sign in as a person of that team | This person sees the database in **Application** on the map. A person of another team does not |
| 178 | Admin: rename a database in Components, then read its NDB again | It keeps the name you gave |
| 179 | Admin: **Components**, **Management**, **Kubernetes management** | The management cluster opens on the clusters it deployed (after the new YAML, 51.7) |
| 180 | Admin, when you have an NSX Manager: its page, then **VPCs and overlay** | Its Tier-1 gateways with their segments, as in NSX |
| 181 | Maintenance admin: **Restore to any minute**, with an empty bucket (2.5f) | The steps, one by one; IT Factory does not answer for about 20 seconds; then **It can go back to**, and a change in the bucket within a minute |
| 182 | The same page: make a component named `before`, wait two minutes, delete it, then **Restore a minute** from before the delete | **Restored**, with one component more **Then** than **Now**. The component is still gone in the database in use |
| 183 | **Keep it as a backup file**, **Download**, then **Drop it** | A file `it-factory-minute-….dump`, and the restored minute is gone |
| 184 | On a test server: the same, then **Switch everyone to it** | Everyone signs in again, and `before` is back. Activity says who asked |
| 185 | Two or three test servers: **Deployment and recovery, Failover drill** | Its steps, then how long it took, and `Nothing was lost.` The stopped server is a replica again |
| 186 | Two test servers: power off the VM of the primary, `sudo bash scripts/standby.sh failover` on the other one, then start that VM again | Its page: `IT Factory is on … now`. On the page of the server in use: **Stepped aside**. The moving address does not move |
| 187 | **Bring it back** | It is a streaming replica again, and `/opt/it-factory/backups` has a file `aside-….dump` there |
| 188 | 2.5g. Any page, then another, as an admin and as a user | Each page opens with nothing missing; the first visit downloads about 280 KB (3.5 MB in 2.5f) |
| 189 | Admin: **IT operations, Clean up, Start**, **By owner** | **No owner known** first, then one block for each owner, with **Its owner says** |
| 190 | Tick a thing that has an owner, **Ask the owners**. Its owner: **IT demands** | `Clean up: 1 thing of yours looks unused`; **Delete it** or **Keep it** (with why), **Send my answers**; in Clean up the answer shows, and a kept thing has no tick |
| 191 | A phone set 3 minutes ahead: sign in with its code | `Your phone is about 3 minutes ahead of the server of IT Factory`; Activity: `Wrong phone code (the phone is +180 s from the server)` |
| 192 | 2.6a. **Network, VMs** | **All clusters** is chosen: every VM, 200 a page, with **Previous** and **Next**. **Group by** and **Find** work on all of them; a name opens its VM |
| 193 | Admin: a Prism Central in **Components**, **Edit**, **Calls at a time** 6, **Save and read now** | **What the last reading gave** says the time, the calls, 6 at a time, and how many were asked again |
| 194 | On the server: `sudo docker compose logs app --since 1h \| grep "page process"` | `3 page processes ready` on a server of 4 vCPU |
| 195 | Admin: 2.6b. **IT operations, Settings**, the account of the readings, **Test it**, then **Save** | `Signs in, but it only reads: its role there is Prism Viewer`, in red; **Save** refuses it with the same reason |
| 196 | Admin: a change of **Clean up** that failed, **Write it again** (after the right account is chosen) | It is checked again, then **Written**; its page says the account it was written with |
| 197 | Admin: **Administration, Components**, a Prism Central, then **Edit**, then **Cancel** | The menu of Administration stays all the way; the crumbs lead back to Components. From **Environments** the same page has the main menu, and its way back says **Environments** |
| 198 | Admin: the page of each Prism Central | No node and no CVM under it. Where there are (before 2.6b): **Remove these copies**; then its only link is to its clusters, which keep their nodes |
| 199 | Admin: 2.6c. A Prism Central with an environment, **Save and read now** | Its clusters that had none, their nodes and CVMs, have its environment; Activity: `Environment … given to …` |
| 200 | The page of a Prism Central, then of a cluster, **Versions** | Every software of LCM, such as MSP and FSM on the Prism Central, Flow Network Security on the cluster, **from Prism** |
| 201 | The Dependency map, the region of the Prism Central | Its NDB and the databases it deployed are in it, not in **Alien world** |
| 202 | **Administration, Categories** | **Prism Central** and **AOS** under Platforms, **VM** under Infrastructure; a VM page shows **VM** first |
| 203 | **First start**: NDB, Nutanix Central, Flow Security Central | Each is added, and its step says **Done**; a wrong NDB password adds nothing |
| 204 | **Administration, Components**, the name of a Prism Central | Its form opens (**Edit …**), in Administration; **Its page** opens its page; **Cancel** comes back to Components |
| 205 | Admin: 2.6d. **Administration, People, Menus and groups** | A line for each group of Groups and rights, every menu **Sees it** |
| 206 | Disaster recovery **Hidden** for a group, then sign in as one of its users | Not in the menu; `#Recovery` says **Not shown to you**; **Ask the admins** puts the ask under the grid |
| 207 | Network **Manages** for a group, then sign in as one of its users | **Administration** at the bottom of the menu, with Network only: Subnets and VLANs, DNS, VPCs and overlay |
| 208 | **Maintenance, Red team**: two local accounts, your phone code, **Save** | Activity: `Red team changed` |
| 209 | As one of them: **Red button**, **One menu**, Storage, why, a phone code | Storage leaves every other menu, admins included; the rest works |
| 210 | The second member: **Open it again**, after the first one asked | Storage is back for everybody; Activity names both |
| 211 | On the server: `sudo bash scripts/ha.sh vip` with an address of another subnet | Refused: `… is not in the subnet of this server` |
| 212 | Admin: 2.6e. **Administration, Applications, Databases**, NDB servers, sharing, backups | Each NDB with its account; Lab FULL and FULL, Staging FULL and VIEW, Production VIEW and VIEW; Lab deleted at once, Staging and Production 7 days, 90 at most |
| 213 | **Applications, Databases, New database**, Lab, **Single VM**, a name, **Check before running** | Its steps; **Create it** asks your NDB user name and password |
| 214 | Your NDB login, **Create it now** | **Running tasks** follows it; the row says **Made**; NDB shows you as its owner, with the tags Owner and Environment; **My secrets** holds its database password, its VM password and its SSH key |
| 215 | **Shared with an AD group**: type three letters of one of your groups, pick it | Its line in the steps; in NDB, the group sees it at the level of the tag (or the row says to add the group in NDB) |
| 216 | **Add storage**, 10 GB, your NDB login | The task ends **done**; NDB shows the storage grown |
| 217 | **Delete** a database of Staging, your NDB login | **Deleted, backups kept**, 7 days left; in NDB, its time machine is still there |
| 218 | **Keep longer**, a date in 30 days | The new date; a date past 90 days is refused |
| 219 | **Delete now** on it | **Deleted**; in NDB, its time machine is gone (or the row says what NDB answered) |
| 220 | As a user who does not manage Databases: the tag **Production** | It cannot be chosen: who manages Databases makes it |
| 221 | **Vault**, an account, **Copy user name**; **My secrets**, a password with a user name, **Copy user name** | The user name is in the clipboard, never the password |
| 222 | **Menus and groups**: Kubernetes **Sees it** for a group, then sign in as one of its users | **Applications** in the menu, with Databases, Kubernetes and Business applications; **Applications** shows a tile for each |
| 223 | A tab opened before an update: another page of the menu | It opens (the new version is read once); if its file still does not come: **This page cannot be opened**, **Reload** |
| 224 | **First start**, NDB, its address in **Name (FQDN) or address**, its CA not trusted | In the step: its CA with its SHA-256 fingerprint, **Trust it and read again** |
| 225 | Then: its certificate for its name only | **Check it for … and read again**; the NDB is added, named by its address |
| 226 | **Certificates**: the same address | **Called by their address, checked for a name**, with **Check it for its address again** |
| 227 | **First start**, Prism Central: **Account**, one of the vault | No user name or password asked; the account of the vault reads it, and no new account is made |
| 228 | **Applications, Software library** as a user whose group does not have it, then by its address (`#Library`) | Not in the menu; **Not shown to you** |
| 229 | **Upload** a file with its SHA-256, close the page in the middle, come back with the same file | It goes on from its last part, then **SHA-256 right** |
| 230 | **Upload** with one character of the SHA-256 changed | **Refused, nothing kept**, and `Library file refused` in Activity |
| 231 | **Link for a VM**, then its command on a VM; the same link 6 hours later | The file, and `OK` from `sha256sum`; later: `This link has ended` |
| 232 | **Fetch from a project site**, PostgreSQL 18.6, **Show its address** | The address, where its SHA-256 is and the proxy, before anything is called |
| 233 | A disk image, **Add to Prism Central**, two clusters, **Run it** | The task, then the image in Prism Central with its SHA-256 |
| 234 | **Build sets**, pg18, **Build it on my VM**, a VM with one empty disk, **Check the VM** | Its host key first, then its system, its disks and **1 disk will be formatted**; nothing written on the VM |
| 235 | **Format 1 disk and build**, close the page, come back 25 minutes later | **Built and tested**, its runbook and its script; `sudo ls /etc/sudoers.d` on the VM has no `it-factory-build` |
| 236 | Admin: **Vault**, **Add**, user name `admin`, **For** `AWX`; then a second one, `admin`, **For** one of your Prism Centrals | Both are in the list, each with its own password. The form says that `admin` is there already, and for what |
| 237 | A third `admin` with the same **For** | `admin · AWX is in the vault already.` **Save changes** stays grey |
| 238 | **First start**, a second Prism Central with its own `admin` and another password | It is read and added; the vault has one more `admin`, for this Prism Central |
| 239 | Admin: **Vault**, an account, **Categories**, **+**; pass the mouse over the families, then click one | Nothing opens until the click; the family you clicked opens and stays under the mouse |
| 240 | Admin: **Applications, DevOps tools**, **Add a tool**, AWX with its address only | **Up**, its version and its certificate. With an account of the vault: its job templates and its last jobs |
| 241 | Stop that AWX (or change its address to a name that does not answer), **Read now** twice | **No answer since** with the hour; Activity says **Tool does not answer** once |
| 242 | **Administration, Application icons**, **Choose several pictures**: a big JPEG and a wide PNG | Both at 128 × 128 with their border gone, the wide one with a remark; after **Keep**, the icons show in DevOps tools, in the library and in Databases |
| 243 | **Software library**, **Fetch from a project site**, PostgreSQL | 18 first, **listed by NDB 2.12**, with 18.6 chosen; 18.7 says **One VM only**; 19 says **not listed** |
| 244 | The same with Rocky Linux 9.7, **DVD ISO**, **Fetch** | It comes from the archive of the project, with its SHA-256 |
| 245 | Server: after a git pull, install the next version from the page | The updater is the one of the new code (`cmp /opt/it-factory/scripts/updater.py /usr/local/sbin/it-factory-updater` says nothing) |
| 246 | Admin: **Vault**, press **For** at the top of the list | The accounts are in the order of what they open; an `admin` without it is after them, with **Not filled yet** |
| 247 | Admin: **Network, DNS records**, **Read the records** | The names of your domain, `read` with the hour; the domain controllers say **never changed here** |
| 248 | **The account that writes**: choose it, **Test its rights** | **Right given** on each zone, or the commands to run on a domain controller |
| 249 | **New record**: a test name and a free address, why, **Write in Active Directory** | Three steps written; within some minutes, **up to date** on each DNS server |
| 250 | **Undo** on this change, twice | The name is gone; the second time, it is refused |
| 251 | **Network, Subnets by VLAN**, **Compare with Active Directory** | Only the addresses that Network does not have; an address you had typed keeps its name after **Add** |
| 252 | A project: **Ticket**, a text, with whom, **Add**; then **Projects** | The ticket is in **Still open**, and the card says **1 ticket open** |
| 253 | A project: **Done**, the text `password: Summer-2026-Lab!` | Refused: **This looks like a password or a key** |
| 254 | **Projects, My day**, **Copy as text**, paste it in a message | What you did today, what is planned, the open tickets |
| 255 | **IT operations, New security policy**, a VM of a project of Prism Central 7.6 | The steps say **in the project** and its name; after the last button, all of them are **Done** |
| 256 | **Software library, Build sets** | Five sets; **mysql**, **mariadb** and **mongodb** with their versions for each system |
| 257 | Admin: **Environments**, a server, **+** in **Accounts that work here**, choose an account | The account is on the server, with **User name** and **Password** |
| 258 | Admin: an account, **Edit**, **RBAC settings**: one team **Copies it**, everyone else **Copies it, after an approval**. Then sign in as someone of each | The team copies it at once; the others have **Ask for access** on the server itself |
| 259 | Admin: an account, **Edit**, **Where it shows**, an environment | It is on each server of that environment |
| 260 | **Applications, Kubernetes** | The management cluster first, then those it manages, with their versions, their nodes and their state |
| 261 | One of them, **Node pools**, then **Nodes** | The pools with their size and their autoscaler; each node with its pool, its address and its use |
| 262 | Stop one worker of a test cluster | Within two minutes: **1 node not ready**, since when, and why |
| 263 | The menu on the left, as an admin | 7 lines; **Network and security** opens on Dependency map, Network and Security, and closes the group that was open |
| 264 | The same on a phone | The page first, **Menu** opens and closes the menu |
| 265 | Admin: **Applications, Software library** | **Distributions**, **Applications**, **Container images** (when the registry is on), **Build sets**. A version of Rocky Linux shows its ISO, its disk image and its OVA on one line |
| 266 | **Applications, Add an application**, a name and a new family | It has its card, in its family; a person who does not manage the library does not see it |
| 267 | **Oracle Database, Fetch from Oracle**, with a fresh `wget.sh` and its token | The files come one after the other, the database in Oracle Database and Grid Infrastructure in its own product; Activity has neither your e-mail nor the token |
| 268 | A project: a `.yaml` file, then one with `password: something` in it | The first is kept, the second refused with its line |
| 269 | Start a long download, then **Maintenance, Servers, Updates**, the next signed file, **Install** | The download is listed; **Install when they end** waits for it, then installs |
| 270 | A DevOps tool with an environment, read by an account with one password for every environment | **Up**, with its lists |
| 271 | **Administration, Add-ons**, the registry on; then **Load an NKP version** | **Complete** once every image was read again (step 66) |
| 272 | On a test cluster of NKP 2.19: one node more in a pool | The steps first; then two readings later, the node is **Ready** (step 67) |
| 273 | Admin: **Administration, Live monitoring, Start live monitoring**, then wait two minutes | Each Prism Central and vCenter has a time under **Last look**, and a number of calls |
| 274 | **Infrastructure, Live monitoring, Clusters**, then a cluster | Its hosts with their CPU and their memory: the same as in Prism or in vCenter, within a few points |
| 275 | **VMs, All**, then a VM that works | Its four curves, and **What could slow it** |
| 276 | Stop a test VM in Prism Central, then **History** | Within two minutes: **Powered off**, with the name of who did it |
| 277 | As a user, with the menu given to their group | Only the VMs of their teams, and no tab **Clusters** |
| 278 | Admin: **Add HYCU**, with its key in the vault | **Backups** shows the jobs of the last day and the last good backup of each VM: the same as in HYCU |
| 279 | An ESXi cluster: **Storage**, then its page | The room of its datastores is the one that vCenter shows |
| 280 | Admin: **Administration, Applications, Kubernetes, Add a machine**, with a test VM (step 71) | **Is it the right machine?** shows a fingerprint: the same as on the VM. **Look at it**: every line green, or a red one that says what to correct |
| 281 | **Set it up**, then open the machine | **Free**, its system, Podman or Docker, its room, and the NKP versions of your library under **Programs on it** |
| 282 | On the VM: `sudo -l -U itfactory-nkp` and `ls /var/lib/it-factory-nkp` | One line of `sudo`, for one program; the folder with `programs` |
| 283 | **Applications, Kubernetes, New NKP cluster**, a Prism Central and a cluster | The node image, a subnet, an API address and a range are filled; **5 Check and start** has the line **Nothing answers there** in green. Send nothing: go back |
| 284 | **Software library, Fetch with a link of Nutanix**, a fresh link of the portal for the program `nkp` | The file, its version and the end of the link; after **Fetch**, the file is kept, and Activity names it without the link |
| 285 | **Send images to Prism Central**: one small ISO, one cluster | **What will happen** first; then the image is in Prism Central, on that cluster only |
| 286 | **Components, Read now** on a Prism Central with Nutanix Files, then **Applications, Nutanix Files** | Each file server with its shares; open one: SMB rights, NFS settings, quotas. **What can this person or group open?** answers for a group you know |
| 287 | **Applications, Object storage**; then choose an access key of the vault under a store, and **Read now** again | Each store with its buckets; with the key, each bucket says who reads and who writes. Nothing changed in Prism (its tasks show none) |
| 288 | `scp` a small ISO to the inbox (step 76), then **Take a file brought with scp** | Listed after 30 seconds; with its SHA-256 it is in the library, and the inbox is empty |
| 289 | **Build sets**: open **pg17** on Rocky Linux 9.7, read its steps | PostgreSQL 17.11; a step **What NDB asks of the VM** after the settings |
| 290 | Build **pg17** on a test VM (step 58), with the user for NDB left at `ndb` | **Built and tested**; the final tests end with **Is it ready for NDB?**, one **LOOK** line about the password of `ndb`. On the VM: `sudo -l -U ndb` shows `NOPASSWD: ALL`, `sudo passwd -S ndb` shows `L` (no password) |
| 291 | If you have it: `ndb_linux_prechecks.sh` on that VM, as part 6 of the runbook says | Its summary says the machine can be onboarded. Send me its lines that say NO |
| 292 | Turn **Reset an AD password** on for a test OU (step 77); as a user, ask for a test account; as an admin, read the steps and **Reset the password**; as the user, **Show the new password** | The steps name the account and the three changes; the password is shown one time; the account signs in with it and must change it; Activity has `AD password reset`, without the password |
| 293 | **Administration, Infrastructure, Passwords of Prism** after a **Read now** | `admin` of your Prism Central with its last change; or the sentence that it did not give the list: then send me the output of `prism-check` |
| 294 | 2.7f: **Security, Sources and changes, Read now** on a Prism Central that says a lot | The message closes when you click it, with its ×, or with Esc; a long one scrolls |
| 295 | 2.7f: **Live monitoring** on your Prism Central, after 10 minutes | No **Not given, vms** line any more. If one stays, it now ends with **Prism Central says: …**: send me that line |
| 296 | 2.7f: **Dependency map, The whole company**, a site, **Logical** | No line at first; point at a cluster, or press its **Linked to**: only its lines; each cluster shows its 3 fullest containers and **+N more**; **Show every line** draws them all |

## Test 4. API forms

1. Admin: **API forms, New form**, then **Add these models**. For the real and complete Nutanix model, paste a link such as `https://developers.nutanix.com/api-reference?namespace=networking&version=v4.4`. The server needs Internet access for that.
2. Choose an action that is easy to undo, such as a VLAN in your lab. Save the form.
3. In **Environments**, add the address of your Prism Central.
4. Open the form, fill it in, and enter your Active Directory account.

**Expected:** `Accepted (202)` or `Created (201)`, and the new object appears in Prism Central, **created by you**. With `root` or `admin` instead of your account, IT Factory refuses.

## Test 5. Passwords, names and documents are really encrypted

1. Add an account named `svc-find-me` whose password is `Find-Me-123`.
2. Add a file to a project, and take an IP address.
3. Add a licence whose serial number is `FIND-ME-LICENCE`.
4. Look for them, and for your own login, in the whole database:

```bash
sudo docker compose exec -T db pg_dump -U itfactory itfactory | grep -c -e 'Find-Me-123' -e 'svc-find-me' -e 'FIND-ME-LICENCE' -e 'jeremie.moreau'
```

**Expected:** `0`.

## Test 6. A domain controller fails

1. Shut down `dc01`.
2. Sign in to IT Factory.

**Expected:** it works, a few seconds slower. **Administration, Directories** says that `dc01` does not answer. Start `dc01` again.

## Test 7. The backup works

A backup that was never restored is only a hope.

1. `sudo bash scripts/backup.sh`
2. In IT Factory, delete the account of test 5.
3. Restore the file that the first command named:
   ```bash
   sudo bash scripts/restore.sh backups/it-factory-2026-12-10-020000.dump
   ```
4. Sign in again.

**Expected:** the account is back, and its password is readable.

**When these seven tests are good, IT Factory is ready for real passwords.** Delete the test accounts first.

---

# Part 3. Updates

## Install a new version

There are two ways. **From the browser**, once the updater is set up ([below](#install-updates-from-the-browser)): you sign the update on your PC and choose it in **Maintenance, Updates**. **With `git pull`**, as here: it always works, also when the updater is not installed. Version 1.0f, which brings the updater, is installed this way.

From 2.4e, **each version comes as two files** (Jerem, 18 December): **`it-factory-2.7f.update`**, its new commits, pulled into your repository ([step 2.2](#step-2-put-the-code-on-gitlab-or-github)), and **`it-factory-2.7f-full.bundle`**, the full package, for a new install or a repository several versions behind ([step 2.2](#step-2-put-the-code-on-gitlab-or-github)). From 2.3c to 2.4d the update was called `it-factory-X.bundle`: the same kind of file. Your `.git/config`, your remote and your signed tags stay as they are.

**1. On your PC.** Leave the file in your Downloads folder. These lines check it, put it in, and send it to GitHub. From 2.5a, the file holds every commit since 2.2, so it works on a repository several versions behind. For version 2.5e:

```bash
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
git checkout main
git bundle verify /c/Users/jerem/Downloads/it-factory-2.7f.update
git pull --ff-only /c/Users/jerem/Downloads/it-factory-2.7f.update main
git fetch /c/Users/jerem/Downloads/it-factory-2.7f.update refs/tags/v2.7f:refs/tags/v2.7f
git push origin main v2.7f
```

**Check:** `git bundle verify` ends with `is okay`, and `git log --oneline -1` shows the commit of `v2.7f`. To install it from the browser instead of with `git pull`, sign it first ([Each new version](#each-new-version)).

| If it says | Then |
|---|---|
| `error: Repository lacks these prerequisite commits` | Your `main` is older than 2.2, the version the update continues from. Start from the full package ([step 2.2](#step-2-put-the-code-on-gitlab-or-github)) |
| `fatal: Not possible to fast-forward, aborting.` | Your `main` has a commit of your own. `git log --oneline v2.5d..main` shows it. Keep it on a branch (`git branch mine`), then `git reset --hard v2.5d` and pull again |
| `error: Your local changes to the following files would be overwritten by merge` | Files of your folder were changed by hand. `git stash` puts them aside, then pull again (`git stash pop` brings them back) |
| `would clobber existing tag` | The tag is already there: nothing to do for that line |

**2. On the server,** make a backup, then install:

```bash
cd /opt/it-factory
sudo bash scripts/backup.sh
sudo git pull --ff-only --tags
sudo git describe --tags
sudo docker compose up -d --build
sudo bash scripts/check.sh
```

Then bring the updater of the page to the same version: `sudo bash scripts/install-updater.sh`. From 2.6j on it does this by itself at its next use, and until you do it `check.sh` says **the updater is not the one of this version**. An old updater undoes good updates (22 December 2026, a server updated by hand up to 2.6f, with an updater from before 2.5e).

`git describe` says `v2.7f`. An older version: your push did not reach the place the server pulls from ([step 3](#step-3-copy-the-code-to-the-server), **Check**). From 2.5c, `check.sh` begins with the version of the folder, and says when the app still runs another one.

The tables of the database are upgraded automatically when IT Factory starts. What people entered is kept.

**Check:** `Everything is fine.` Wait 30 seconds and run the last line again if it is not. Until the updater is set up, one line says `INFO the updater is not installed`: that is not a problem.

## Install updates from the browser

From 1.0f. IT Factory cannot change its own files: its container is read-only. A small service on the server, the updater, does it when an admin asks in **Maintenance, Updates**. It installs nothing that is not signed by your own key, and that does not continue from the version in use.

| Where | What |
|---|---|
| Your PC | Your signing key, `~/.ssh/it-factory-release`. It never leaves your PC |
| The server | The public part of your key, in `/etc/it-factory/update-signers`, which only root can change. The updater, `/usr/local/sbin/it-factory-updater`, started by systemd |
| IT Factory | Only hands the file to the updater and shows its answers |

### Once: set it up

**1. On your PC,** in your repository (Git Bash or MSYS2 UCRT64), once:

```bash
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
git config user.email
bash scripts/sign-update.sh --new-key
bash scripts/sign-update.sh --server-line
```

The first line must say `admin@emeagso2026.local`: the key is named after it (set it as in [step 2.2](#step-2-put-the-code-on-gitlab-or-github)).

`--new-key` creates your signing key. Choose a passphrase: Git asks for it each time you sign. **Save a copy** of `~/.ssh/it-factory-release` in a safe place that is not the server: without it, nobody can sign updates for your server any more (you would then make a new key and replace the line on the server). The second line prints a command that starts with `echo 'jerem`.

**2. On the server,** paste the line it printed. Then:

```bash
cd /opt/it-factory
sudo bash scripts/install-updater.sh
sudo bash scripts/check.sh
```

**Check:** the first command ends with `Ready.` and the name of your key. `check.sh` shows `OK the updater is ready`. **Maintenance, Updates** says **Installed and ready**, and lists your key under **Allowed signers**.

**After the update to 2.3b,** run it again on each server, then restart IT Factory: the updater 3 runs Deployment and recovery (with a one-shot folder, `/run/it-factory-ha`, for a password typed in the page) and the logs service. Until then, those pages say what to run.

```bash
cd /opt/it-factory
sudo bash scripts/install-updater.sh
sudo docker compose up -d
```

### Each new version

**1. On your PC, one command signs it** when your repository holds 2.5a or later: give the script the file itself. It takes the version out of it, signs it, and writes `it-factory-2.7f-signed.bundle` beside it. Your own files are not touched, changed by hand or not. Then it prints two lines to paste: one for GitHub, one that brings your folder to the new version.

```bash
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
bash scripts/sign-update.sh /c/Users/jerem/Downloads/it-factory-2.7f.update
```

**Or step by step,** as before 2.5a: pull the `.update` file, sign it, and keep GitHub in step.

```bash
cd /c/Users/jerem/Documents/NUTANIX/it-factory/it-factory
git checkout main
git pull --ff-only /c/Users/jerem/Downloads/it-factory-2.7f.update main
git fetch /c/Users/jerem/Downloads/it-factory-2.7f.update refs/tags/v2.7f:refs/tags/v2.7f
ITFACTORY_OUT=/c/Users/jerem/Downloads bash scripts/sign-update.sh 2.7f
git push origin main v2.7f release-2.7f
```

Both ask for the passphrase of your signing key, and write `it-factory-2.7f-signed.bundle` in `C:\Users\jerem\Downloads`. That is the file to upload: the `.update` file I send you is not signed, and the server refuses it. Sign in the same shell where you made the key (`~/.ssh/it-factory-release` is not the same folder in Git Bash and in MSYS2).

**When the server is several versions behind:** from 2.5a, the same signed file works on a server on 2.2 or on any version after it, in one step. For a smaller file, give the version the server has now:

```bash
bash scripts/sign-update.sh 2.7f --from 2.6k
```

A server on 2.2 to 2.4c needs the Python packages of the versions in between on your mirror first (the top of this guide lists them). The version in use is in **Maintenance, Updates**, under **This server**. The migrations in between run when IT Factory starts, in order.

**2. In IT Factory:** **Maintenance, Updates**, **Update file**, choose `it-factory-2.7f-signed.bundle`. The updater checks it, in this order, and stops at the first problem:

| Check | Refused when |
|---|---|
| It is an IT Factory update | It is not a file made by `sign-update.sh`. From 2.5a, the `.update` file itself says `not signed yet`, and the command that signs it |
| It continues from the version in use | The server is older than the version it continues from, or its code was changed by hand |
| Signed by an allowed key | It is not signed, or by a key that is not in `/etc/it-factory/update-signers` |
| Version | The signed tag and the code inside say different versions |
| This server cannot unpack the file (2.6g) | The file is cut or damaged. The page gives its size and its SHA-256, as this server got it: `sign-update.sh` prints the same two for the file on your PC. Not the same: choose the file again |

**The page says nothing after the name of the file, or that the updater has not answered** (2.6g says it by itself): on the server, `sudo systemctl start it-factory-updater.service`, then `sudo journalctl -u it-factory-updater.service -n 30 --no-pager`.

**A small file is safer than a big one.** For servers that are all on the version just before, `--from` makes a file of about 1 MB instead of more than 60 (`sign-update.sh` prints the line).

When all four pass, the page shows what is new. Press **Install 2.7f**. The updater makes a backup, moves the code to the signed version, builds it, restarts IT Factory and runs `check.sh`. The page follows each step, and goes on by itself while IT Factory restarts. Then press **Open the new version**.

**When something runs (2.7b),** the page lists it before anything begins: a download, an automation, IT operations, a new database, a cluster being deployed, images on their way to the registry. **Install when they end** puts the update in a queue: it installs by itself, even with the page closed, and no new long task starts meanwhile. **Install now** cuts them. While it waits: **Install now**, or **Do not install it**. After 12 hours it gives up, and says what still runs. Scans and readings are not waited for, they start again after it; a golden image goes on inside its VM, and IT Factory follows it again. Going back to the version before, and `git pull`, do not wait.

**If the new version fails its checks,** the updater goes back by itself: the code of before, and the backup made just before. The page says which check, and nothing is lost. From 2.5e, only what worked just before the update counts: a line that was a `PROBLEM` in `sudo bash scripts/check.sh` before (a DNS name to set, a certificate near its end) does not undo an update. On 2.5d and older every line counts: if `check.sh` shows a `PROBLEM`, settle it before you update from the page.

**With two or three servers (2.3b),** sign and upload once, on the page of the server that holds the moving address. The updater installs the new version there first (backup, migrations, checks), then on each other server, one at a time: its code, its images, its start on the new version. A server that does not start it goes back to the version it had, and the page names it with the reason (its logs: **Maintenance, Logs**, every server). **Go back** follows the same way.

**Go back later:** **Installed versions**, **Go back to 1.2**, and click a second time. It restores the backup made just before the update: **everything changed in IT Factory since then is lost**. A backup of the moment is made first, in case.

**On the server,** the folder follows: `sudo git -C /opt/it-factory log --oneline -1` shows the new version. Versions installed with `git pull` appear as **With git pull** on the page. To remove the updater: `sudo bash scripts/install-updater.sh --remove`. On Kubernetes, the page is not used: update with `helm upgrade` ([Migration 3](#migration-3-to-kubernetes)).

## Go back to the old version

An update installed from the browser is undone from the same page ([above](#install-updates-from-the-browser)). After a `git pull`, use the backup made just before the update. What people changed since is lost.

**With [Restore to any minute](#step-52-restore-to-any-minute-optional-25f) on, to a version before 2.5f:** turn it off on its page first (from the browser, the updater does it for you). Else PostgreSQL keeps every change for a program that is not there any more, and the disk fills up.

```bash
cd /opt/it-factory
sudo ls -t backups/ | head -3
read -rp "Backup made just before the update (a name from the list above): " F
read -rp "Tag of the version you had before (such as v2.2): " TAG
sudo git checkout "$TAG"
sudo docker compose build
sudo bash scripts/restore.sh "backups/$F"
sudo bash scripts/check.sh
```

Later, to follow the new versions again: `sudo git checkout main`.

If you forget the restore, nothing breaks: IT Factory refuses to start, and its log says that the database was upgraded by a newer version.

---

# Part 4. Migrations

| I want to | Use |
|---|---|
| Use my own PostgreSQL server | [Migration 1](#migration-1-to-your-own-postgresql-server) |
| Move to another Docker server | [Migration 2](#migration-2-to-another-docker-server) |
| Move to Kubernetes | [Migration 3](#migration-3-to-kubernetes) |
| Change the master key | [Migration 4](#migration-4-change-the-master-key) |

## Migration 1. To your own PostgreSQL server

People can look but not change anything during the move. It takes less than a minute, then everyone signs in again.

**1. Prepare the new server.** Use PostgreSQL 18, like the one that comes with IT Factory (13 or later works). On it, with `sudo -u postgres psql`:

```sql
CREATE ROLE itfactory LOGIN PASSWORD 'choose-a-long-password';
CREATE DATABASE itfactory OWNER itfactory ENCODING 'UTF8' TEMPLATE template0;
```

In its `pg_hba.conf`, allow the IT Factory server:

```
hostssl  itfactory  itfactory  192.168.1.60/32  scram-sha-256
```

In its `postgresql.conf`, check that `listen_addresses` lets it answer the network, and that `ssl = on` with a certificate. Open port 5432 in its firewall, and restart it. If that server runs Rocky Linux, first run `sudo restorecon -Rv /var/lib/pgsql`: without it, SELinux may stop PostgreSQL from reading a certificate you copied there.

**2. Make a backup:** `sudo bash scripts/backup.sh`

**3. Move.** In IT Factory: **Maintenance, Database**. Fill in the new server, press **Check this server**, then **Move everything**.

Choose **Encrypted, and its certificate is checked** if the certificate of PostgreSQL comes from your PKI. Otherwise, choose **without checking its certificate**.

**Check:** sign in again. **Maintenance, Database** shows the new address. Open one password.

**To go back:** press **Go back** on the same page. Changes made since the move are lost.

**4. A few days later, stop the old database:**

```bash
cd /opt/it-factory
sudo docker compose stop db
sudo sed -i 's/^COMPOSE_PROFILES=/#COMPOSE_PROFILES=/' .env
sudo docker compose up -d
sudo bash scripts/check.sh
```

Then press **Forget it** in **Maintenance, Database**.

> **`scripts/backup.sh` does not work any more from here.** Turn it off with `sudo systemctl disable --now it-factory-backup.timer`, and back up the new PostgreSQL server instead.

## Migration 2. To another Docker server

You need two things from the old server: the **master key** and a **backup**.

**1. On the old server:**

```bash
cd /opt/it-factory
sudo docker compose stop app
sudo bash scripts/backup.sh
```

**2. On the new server**, do [step 1](#step-1-prepare-the-server), 2.3 and [step 3](#step-3-copy-the-code-to-the-server). Then put the **old** key in place, before anything else:

```bash
sudo install -d -m 700 /etc/it-factory /opt/it-factory/backups
sudo sh -c 'cat > /etc/it-factory/master.key'     # paste the key of the old server, press Enter, then Ctrl+D
cd /opt/it-factory
sudo bash scripts/setup.sh it-factory.myhomelab.local
sudo docker compose up -d --build
```

The script must say `Master key:  kept`. Copy the backup file to `/opt/it-factory/backups/`, then:

```bash
sudo bash scripts/restore.sh backups/THE-FILE.dump
sudo bash scripts/check.sh
```

**3. Change the DNS name** `it-factory.myhomelab.local` to the new address.

**Check:** sign in, and open one password. Keep the old server turned off for a week before deleting it.

## Migration 3. To Kubernetes

| | Way A, recommended | Way B |
|---|---|---|
| Database | Your own PostgreSQL server | PostgreSQL inside Kubernetes |
| Setting | `database.external: true` | `database.external: false` |
| To go back | Start Docker again: the data did not move | Restore a backup |
| First do | [Migration 1](#migration-1-to-your-own-postgresql-server) | Nothing |

Both need Helm, an ingress controller, and the image in a registry that Kubernetes can reach. The image comes from [Option B](#option-b-the-image-comes-from-a-registry), or from the Docker server:

```bash
sudo docker tag it-factory:local registry.myhomelab.local/jerem/it-factory:1.0d
sudo docker push registry.myhomelab.local/jerem/it-factory:1.0d
```

**1. Create the secrets.** `master.key` is the file of your Docker server, copied for a moment to the machine where `kubectl` runs.

```bash
kubectl create namespace it-factory
kubectl -n it-factory create secret generic it-factory-master-key --from-file=master.key
kubectl -n it-factory create secret tls it-factory-tls --cert=it-factory-full-chain.crt --key=it-factory.key
```

Then one of these two lines:

```bash
# Way A
kubectl -n it-factory create secret generic it-factory-database --from-literal=url='postgresql://itfactory:PASSWORD@pg01.myhomelab.local:5432/itfactory?sslmode=require'
# Way B (letters and digits only)
kubectl -n it-factory create secret generic it-factory-database --from-literal=password='LettersAndDigits'
```

**2. Write your settings** in `my-values.yaml`:

```yaml
image:
  repository: registry.myhomelab.local/jerem/it-factory
host: it-factory.myhomelab.local
database:
  external: true        # false for way B
ingress:
  className: traefik    # or nginx
```

**3. Stop IT Factory on Docker**, so that two copies never work at the same time:

```bash
sudo docker compose stop app
```

Way B only: also run `sudo bash scripts/backup.sh`, and copy the file it names to the machine where `kubectl` runs.

**4. Install:**

```bash
helm upgrade --install it-factory helm/it-factory -n it-factory -f my-values.yaml
kubectl -n it-factory rollout status deployment/it-factory
```

**5. Way B only: put the data in.**

```bash
kubectl -n it-factory scale deployment/it-factory --replicas=0
kubectl -n it-factory exec it-factory-db-0 -- dropdb -U itfactory --if-exists --force itfactory
kubectl -n it-factory exec it-factory-db-0 -- createdb -U itfactory itfactory
kubectl -n it-factory exec -i it-factory-db-0 -- pg_restore -U itfactory -d itfactory --no-owner --exit-on-error < THE-FILE.dump
kubectl -n it-factory scale deployment/it-factory --replicas=1
```

**6. Change the DNS name** `it-factory.myhomelab.local` to the address of the ingress.

**Check:** `kubectl -n it-factory get pods` shows everything `Running` and `1/1`. Sign in, and open one password. Then delete the copies of `master.key` and of the certificate key that you made for step 1.

**To go back, way A:** `helm uninstall it-factory -n it-factory`, change the DNS name back, then `sudo docker compose up -d` on the Docker server.

## Migration 4. Change the master key

Do it if someone who knew the key leaves. IT Factory is closed for about a minute.

```bash
cd /opt/it-factory
sudo bash scripts/backup.sh
sudo docker compose stop app
sudo bash -c 'umask 077; head -c 32 /dev/urandom | base64 > /etc/it-factory/new.key; chown 10001:10001 /etc/it-factory/new.key; chmod 400 /etc/it-factory/new.key'
sudo docker compose run --rm -v /etc/it-factory/new.key:/run/secrets/new.key:ro,z app change-master-key /run/secrets/new.key
```

It must say how many secrets were encrypted again. Only then:

```bash
sudo mv /etc/it-factory/master.key /etc/it-factory/old.key
sudo mv /etc/it-factory/new.key /etc/it-factory/master.key
sudo docker compose up -d --force-recreate app
```

**Check:** sign in, and open one password. Save the new key as in step 4. Backups made **before** the change still need the old key: keep both until those backups are gone.

---

# Part 5. Replication and copies

From 2.0. IT Factory holds the passwords that repair the lab: it must not live only on the server it protects. Choose one design or combine them. **Maintenance, Replication** shows where each one stands, and `/metrics` gives the same to Prometheus.

| Design | What you get | Data lost when server A dies | Back in service | Section |
|---|---|---|---|---|
| 1. Standby from backups | Server B restores each copy of server A, every hour or more often | Since the last copy (an hour by default) | Minutes: one command on B, then the DNS name | [5.2](#52-standby-from-backups) |
| 2. Streaming replica | Server B receives every change of server A within a second, over TLS | A second at most | Minutes: one command on B, then the DNS name | [5.3](#53-streaming-replica) |
| 3. Both | 2, plus the copies of 1 kept on B as files: a second safety net if the replica is damaged | As 2 | As 2 | [5.4](#54-both-streaming-and-copies) |
| 4. Two app servers on HA PostgreSQL | Two servers answer at once behind a VIP, on your PostgreSQL with Patroni | None (Patroni) | Nothing to do: the VIP moves | [5.5](#55-two-app-servers-on-one-highly-available-postgresql) |
| Encrypted export to S3 | A locked copy in Nutanix Objects (or MinIO, AWS) on a schedule, kept away from the lab | Since the last export | A new server, then a restore | [5.1](#51-encrypted-export-to-s3) |

In every design the **master key** of server A is needed to open the data: copy it once to server B as in [Migration 2](#migration-2-to-another-docker-server), step 2, and keep it apart from the copies. Test a failover once, before you need it ([5.6](#56-failover-and-the-test-you-do-once)).

**From 2.3b, Maintenance, Deployment and recovery does it from the browser:** a second server as a streaming replica (design 2), or three servers with PostgreSQL under Patroni: [Part 6](#part-6-deployment-and-recovery-23b).

## 5.1 Encrypted export to S3

**Where:** Nutanix Objects (or any S3), then your browser: **Maintenance, Replication**.

1. In Objects, make a bucket such as `it-factory-exports`, and an access key that can only write, list and delete in it. Turn on **versioning** or **WORM** on the bucket if you want copies nobody can change.
2. Publish the certificate authority of Objects in **Certificates** ([Step 26](#step-26-trust-the-ca-of-a-server-optional) reads it for you).
3. **Encrypted export to S3:** the endpoint (`https://objects.emeagso2026.local`), the bucket, a folder, the access key and the secret key, and an **export password** of 12 characters or more. Choose how often and how many to keep, tick **Send an export on a schedule**, then **Save**.
4. **Test the bucket** writes, lists and deletes a small file. **Export now** sends one at once; **List the exports** shows them.

Each export is the backup file of the **Database** page: locked with the export password, and every secret inside still encrypted with the master key. Nobody opens it with only one of the two. Keep the export password in your password manager or safe, **not** next to the master key. With two app servers, only one of them sends each export.

**A lost server:** `scripts/rebuild.sh` does all of it, on a new VM: [6.7](#67-one-server-a-new-vm-from-the-last-export).

**Restore an export by hand** on a server with the same master key (a new one: Part 1 up to step 5, with the old key as in Migration 2), at the same version of IT Factory or, from 2.5e, at a newer one:

```bash
cd /opt/it-factory
sudo docker compose exec app python -m itfactory s3-list
read -rp "Name of the export: " NAME
sudo docker compose exec app python -m itfactory s3-get "$NAME" /tmp/export.it-factory
sudo docker compose exec -it app python -m itfactory restore /tmp/export.it-factory --replace
```

On a new server whose IT Factory is still empty, give the bucket in the command instead, before `s3-list`: `sudo docker compose exec -e S3_ENDPOINT=https://objects.emeagso2026.local -e S3_BUCKET=it-factory-exports -e S3_PREFIX=it-factory/ -e S3_ACCESS_KEY=… -e S3_SECRET_KEY=… app python -m itfactory s3-list` (and the same for `s3-get`); the CA of Objects must be published, or given with `-e S3_CA_FILE=`.

## 5.2 Standby from backups

**Where:** two Rocky Linux servers: A, the one in use, and B, installed the same way (Part 1, steps 1 to 5, the same version) with the master key of A in `/etc/it-factory/master.key`.

1. **On server B:**
   ```bash
   cd /opt/it-factory
   sudo bash scripts/standby.sh receiver
   ```
   Answer `r` to restore each copy as it comes. It asks for a line that server A prints in the next step: run step 2 in another window, then paste it. It ends with the SSH key of server B.
2. **On server A:**
   ```bash
   cd /opt/it-factory
   sudo bash scripts/standby.sh sender
   ```
   Give the address of server B, paste the printed `ssh-ed25519` line on B, press Enter, check that the key of server B is the one B showed, and choose how often (every hour by default). The first copy is sent at once.

Server A makes a backup (`scripts/backup.sh`) and sends it over SSH with its own key, which can only hand a copy to `standby.sh receive` on B: no shell, no forwarding. Server B checks the copy, restores it into a new database and swaps it in only when everything worked, and keeps the last 7. Its IT Factory stays stopped. Each copy is written in **Activity** (`Standby copy sent` or `Standby copy failed`) and shown in **Maintenance, Replication**.

`sudo bash scripts/standby.sh status` shows the next copy and the last ones, on either server. `sudo bash scripts/check.sh` on B says whether a copy came in the last 25 hours. To stop: `sudo bash scripts/standby.sh off` on A.

## 5.3 Streaming replica

**Where:** server A, the one in use, and server B, installed as in 5.2 (same version, master key of A). Both use the built-in database.

1. **On server A:**
   ```bash
   cd /opt/it-factory
   sudo bash scripts/replica.sh primary
   ```
   Give the IP address of server B, and the address of A that B reaches. IT Factory restarts once (a few seconds). It prints a block to paste on B, the address of A, a replication password and the database password of A, shown only now.
2. **On server B:** paste the block (the certificate of server A), then:
   ```bash
   cd /opt/it-factory
   sudo bash scripts/replica.sh standby
   ```
   Give the address of A and the two passwords, and type `yes`. It replaces the database of B with a live copy of A, then says `Server B follows server A`.

How it is protected: the database of A is published on the address of A only, for server B only (`pg_hba.conf`: the `replicator` role, from B's address, over TLS, with SCRAM). B checks A's certificate (`verify-full`): nobody can stand in for A. IT Factory on A keeps its own internal network. A replication slot keeps the changes B has not received yet, up to 10 GB; after that, run step 2 again. The database of B is read-only and its IT Factory stays stopped.

**Maintenance, Replication** shows the replica and how far behind it is; `sudo bash scripts/replica.sh status` shows it on either server; `check.sh` checks it on both. To stop: `sudo bash scripts/replica.sh off` on A.

## 5.4 Both: streaming and copies

Do 5.3, then 5.2. On B, `standby.sh receiver` sees the replica and keeps the copies as files instead of restoring them. If the replica is ever damaged, restore the last good copy: `sudo bash scripts/restore.sh /var/lib/it-factory-standby/copies/THE-FILE.dump` after a failover.

## 5.5 Two app servers on one highly available PostgreSQL

**Where:** your PostgreSQL with Patroni (such as the NDB PostgreSQL 18 golden image: etcd, Patroni, HAProxy, Keepalived), two IT Factory servers A and B, and two small load balancers with HAProxy and Keepalived. Examples: `deploy/ha/`.

1. On server A, move the database to the Patroni cluster: [Migration 1](#migration-1-to-your-own-postgresql-server), with the address of its HAProxy on the port that always leads to the primary (5000 in the golden image). Then, as a superuser of that PostgreSQL: `GRANT pg_monitor TO itfactory;` (the Replication page then shows its replicas).
2. Install server B as in [Migration 2](#migration-2-to-another-docker-server), steps 2 and 3, with the master key of A, but **without** a restore: in its `.env`, the same `DATABASE_URL` as A, no `COMPOSE_PROFILES=builtin-db`, the same `ITFACTORY_HOST`, and `ITFACTORY_COPY_NAME` set to its own short name (`setup.sh` writes the host name there). Then `sudo docker compose up -d --build`.
3. On the two load balancers: `deploy/ha/haproxy.cfg` and `deploy/ha/keepalived.conf`, with your addresses. Point the DNS name of IT Factory to the VIP.
4. **Maintenance, Replication** lists both copies, running, with their version.

Both servers answer at once: sign-ins are kept in the database, so any server can answer any request. Scans, Prism readings and S3 exports start on one server only (each slot is taken under a lock in the database). Your own HTTPS certificate is kept in the database, so both servers show it. **Updates:** each server is updated on its own (its Updates page or `git pull`); update the second one right after the first. The Updates page warns while more than one copy runs. Migrations only add columns and tables, so the copy not yet updated keeps working for those minutes.

## 5.6 Failover, and the test you do once

**When server A is lost** (designs 1, 2 and 3), on server B:

```bash
cd /opt/it-factory
sudo bash scripts/standby.sh failover
```

Make sure first that server A is stopped or cut off for good: IT Factory must never run on both. (With the servers of **Deployment and recovery**, from 2.5f, a server A that comes back steps aside by itself: [6.3](#63-add-one-server-way-2).) The command promotes the database of B (streaming), starts IT Factory and runs `check.sh`. With the moving address, nothing else is to do: it comes to B within seconds. Without it, move the DNS name (A and PTR records) to B. With a streaming replica, people stay signed in; with copies, everyone signs in again. Later, protect server B in turn: reinstall the old A as its standby, with 5.2 or 5.3 in the other direction.

**Test it once**, before you need it: on a copy of server B (a clone of the VM, on a network that cannot reach server A), run the failover, sign in with the emergency account, and open one password. Then delete the clone. Write down how long it took.

---

# Part 6. Deployment and recovery (2.3b)

**Where:** **Maintenance, Deployment and recovery**, as a maintenance admin. The page shows the servers, the moving address, and the three ways side by side, with what each one loses when a server is lost:

| Way | Servers | Data lost when a server is lost | Back in |
|---|---|---|---|
| 1. A new VM from the last export | One | Back to the last export | About 30 minutes ([6.7](#67-one-server-a-new-vm-from-the-last-export)) |
| 2. Two servers | A primary, and a streaming replica with its add-ons ready | Seconds at most | About 2 minutes: Make it the primary, or one command ([6.3](#63-add-one-server-way-2)) |
| 3. Three servers | PostgreSQL 18 with Patroni and etcd on each, synchronous | None | About 30 seconds, by itself ([6.4](#64-add-two-servers-way-3)) |

**Update to 2.5e or later before you add a server.** From 2.3b to 2.5d, **Add one server**, **Add two servers**, **Make it the primary** and `standby.sh failover` stopped before their end: they had been tried on stand-ins only. From 2.5e they are tried on real servers before each version (Docker, Compose, SSH, Keepalived, PostgreSQL, Patroni and etcd, in my workspace).

The page asks the updater of the server that holds the moving address. Each action is one of a fixed list, its values checked by the updater and again by `scripts/ha.sh`; the page shows each step as it runs, **Running tasks** follows it on every page, and Activity records it. The same actions run in the shell: `sudo bash scripts/ha.sh` lists them.

## 6.1 Before you start

**The updater 3:** after the update to 2.3b, `sudo bash scripts/install-updater.sh` then `sudo docker compose up -d` ([Part 3](#once-set-it-up)).

**The network:**
- **One VLAN** for every server and the moving address: Keepalived moves the address inside one VLAN only, and PostgreSQL lets the other servers in by `samenet`. Stretch it if a server goes to another site.
- **Free addresses:** one per server, and the moving address (4 for three servers), each with an A and a PTR record.
- **Between the servers:** TCP 22 from the server that adds; with three servers 2379 and 2380 (etcd), 5432 (PostgreSQL) and 8008 (Patroni); and VRRP (IP protocol 112) for the moving address. IT Factory opens 2379, 2380, 5432 and 8008 in firewalld to the other servers only. If a Flow policy covers the VMs, allow the same there.

**Each new VM:** Rocky Linux 10 like the first server ([step 1](#step-1-prepare-the-server): same size, the second disk on `/data`, the time in sync), and a user `sysadmin` that may use sudo, with a password. IT Factory installs Docker on it. The sample cloud-init file does all of it at the first boot: change only its name (`itf-2`, `itf-3`) and its address.

## 6.2 The servers' SSH key

**Make the servers' key** (later: **Make a new key**). It is an ed25519 key, `it-factory-servers`. Its private part is kept sealed in the vault (**Show the private key**, written in Activity: keep a copy where the master key is kept) and root only on each IT Factory server, in `/etc/it-factory/ssh/`. When a server is added, the password of `sysadmin` is typed once, used to add the key with a sudo rule that allows only IT Factory's own script (`/usr/local/sbin/it-factory-ha`), and never kept. Once the key works, password sign-in over SSH is turned off there (`PasswordAuthentication no` in `/etc/ssh/sshd_config.d/00-it-factory.conf`, after `sshd -t`); nothing is turned off if the key fails. The console of the VM in Prism still takes the password.

**The first server opens to the others in the same way** (2.5e), so that whichever server is the primary later can manage the others: the key opens its account `sysadmin`, for IT Factory's own script only. If it has no such account, IT Factory makes one, with no password. Its own password sign-in does not change. When the last other server is removed, this goes too.

**Check every server** signs in to each server with the key and says what it finds.

## 6.3 Add one server (way 2)

1. **Add one server**: its name (`itf-2`), its address, its site (such as `Lyon DC2`).
2. **Connect and read its host key.** Compare the fingerprint with the console of the VM: `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. When it is the same: **It is the same: trust it**.
3. The password of `sysadmin`, then **Add the server**.

The steps: the key; Docker; IT Factory with its master key and settings; the database streamed over TLS (a replica); the add-ons built and stopped, ready for a failover; the moving address joined as backup; the checks. Most of the time goes to Docker and the images.

**When the primary is lost:** on the replica, `cd /opt/it-factory && sudo bash scripts/standby.sh failover` ([5.6](#56-failover-and-the-test-you-do-once)). The moving address follows within seconds. While both answer, **Make it the primary** does a planned switch: IT Factory stops on the primary, the last change reaches the replica, it is promoted, the moving address moves, and the old primary becomes its replica. IT Factory does not answer for about 15 seconds, then for about 5 more when the old primary starts to follow. If the replica does not take over, IT Factory starts again where it was.

**When the old primary comes back** (2.5f; Nutanix starts a lost VM again by itself), its IT Factory sees within seconds that the other server has the work, and **steps aside**: its page says where IT Factory is, nothing runs there, nothing can be changed, and the moving address stays where it is. The page of the server in use says **Stepped aside: it waits to come back**. Press **Bring it back**: it gets this version if it has another one, its database of before is kept there in `/opt/it-factory/backups/aside-….dump`, then it copies the database in use and follows it, as the replica. IT Factory here starts again once. On two test servers with a small database it took 23 seconds; most of it is the copy. To give it the work back after: **Make it the primary**.

The same button copies the database again to a replica that was away for too long (more than 10 GB of changes).

**Only if the server in use is lost for good** while the other one is aside, give the work back to the one that is left, with its own data:

```bash
cd /opt/it-factory
sudo docker compose exec app python -m itfactory take-work
```

What was changed on the lost server since the failover is not there. If the lost server comes back after all, it steps aside in turn.

## 6.4 Add two servers (way 3)

From one server. With two, remove the replica first ([6.5](#65-remove-a-server)): its VM can be one of the two.

1. **Add two servers**: for each one, its name (`itf-2`, `itf-3`), address and site; **Connect and read its host key**, compare, trust it, as in 6.3.
2. The password of `sysadmin` (**The same password on both servers**, or one each), then **Add the two servers**.

IT Factory builds the image `it-factory-patroni` on each server (PostgreSQL 18, Patroni 4.1.6, etcd 3.6.18: `addons/patroni`), makes the certificates of etcd, PostgreSQL and Patroni from a CA of its own, then moves the database into Patroni during a short stop (everyone signs in again). PostgreSQL is synchronous: a change is on two servers before it is confirmed. The database that came with IT Factory stays on the first server, stopped, in the volume `it-factory_db18`. Without Internet, give in `.env` copies kept in Harbor: `POSTGRES_IMAGE`, `BASE_IMAGE`, `ETCD_IMAGE`, and `PIP_INDEX_URL`.

**When a server is lost:** nothing to do. Patroni makes another server the primary within about 30 seconds (`itf-2` before `itf-3`), and the moving address follows the server whose database takes changes. With two servers lost, the last one stays read-only until another comes back: nothing is lost. **Make it the primary** is offered on the synchronous standby only, so that Patroni hands over without losing a change.

`backup.sh`, `restore.sh` and `check.sh` work with three servers: a restore stops IT Factory on every server and goes in all or nothing.

## 6.5 Remove a server

**Remove**, type its name, **Remove it**. Its VM and its files are kept; the servers' key, the keys of the bucket of Restore to any minute and its nightly backup are taken off it. Password sign-in stays off there: to add it again, first on its console, `sudo rm -f /etc/ssh/sshd_config.d/00-it-factory.conf && sudo systemctl reload sshd`. Not the primary (way 2), nor the server that holds the moving address or leads PostgreSQL (way 3): make another server the primary first. **After a site is lost:** remove its server first, then add one on another site.

## 6.6 Updates with two or three servers

One upload, on the page of the server that holds the moving address: that server first, then each other server, one at a time ([Part 3](#each-new-version)).

## 6.7 One server: a new VM from the last export

The export to S3 must run ([5.1](#51-encrypted-export-to-s3)). When the server is lost, make a VM like it with the same address, copy the newest code to it as in [step 3](#step-3-copy-the-code-to-the-server), then:

```bash
cd /opt/it-factory
sudo bash scripts/rebuild.sh
```

It asks: whether to install Docker, the name and the moving address, the master key (hidden), then where from: `export`, as here, or `minute`, when **Restore to any minute** was on ([step 52](#step-52-restore-to-any-minute-optional-25f), 52.3). For an export: the S3 endpoint, bucket, folder and access key, the CA file of Objects, and the secret key (hidden). It takes the newest export, asks its password, restores it (an IT Factory that somebody used already asks you to type `replace`), starts IT Factory and runs `check.sh`. Everyone signs in again.

From 2.5e the code can be newer than the one the lost server ran: an export made by any version since 2.2 is restored, then brought up to this version, as an update does. The other way round, an export of a newer version is refused, with the version to install first. Before 2.5e both had to be the same version.

## 6.8 Every server on your own PostgreSQL

Prepare the PostgreSQL server as in [Migration 1](#migration-1-to-your-own-postgresql-server), step 1, but let **every** IT Factory server in, in its `pg_hba.conf` and its firewall. Then **Maintenance, Database**: fill it in, **Check this server**, **Move everything**. With several servers the move goes through the updater:

1. Every server checks that it reaches the new database: if one does not, nothing stops.
2. IT Factory stops on every server (everyone signs in again).
3. Everything is copied and compared. A copy that fails starts every server again on its own database: nothing changed.
4. Every server takes the new address (sealed with the master key, and `DATABASE_URL` in `.env`). A server that does not answer is left out: it cannot change anything, since its etcd has no majority any more; remove it when it is back.
5. The databases that came with the servers stop (their volumes are kept) and their ports close. `scripts/backup.sh` copies only those databases, so its timer goes off: back up your PostgreSQL server.

Another server is then installed by hand, as in [5.5](#55-two-app-servers-on-one-highly-available-postgresql), step 2.

## 6.9 The failover drill (2.5f)

**Maintenance, Deployment and recovery, Failover drill**, with two or three servers. Do one at a quiet time, then once or twice a year: a failover that nobody tried is a hope.

Type `drill`, then **Stop itf-1 now**. IT Factory:

1. checks that the other server has the same version and follows closely; else nothing is stopped;
2. writes a mark in the database five times a second;
3. stops every container of the primary at once, as if its VM were lost;
4. lets the other server take over, and measures the time until IT Factory answers again on the moving address;
5. looks for the last mark that the lost server had accepted: it says whether a change was lost;
6. brings the stopped server back, as a replica, and checks every server.

The page keeps the last drill, such as `itf-2 took over from itf-1 in 11 seconds. Nothing was lost.` (two test servers), and Activity has each one. People stay signed in. With two servers the other one takes over because the drill tells it to, as you do with `standby.sh failover`; with three, Patroni decides alone, as on the day a server is lost. If the other server does not take over, the stopped one is started again and goes on.

---

# Option B. The image comes from a registry

Instead of building on the server, GitLab or GitHub builds the image at each push. Use it when several servers, or Kubernetes, need the same image.

| | Local GitLab | GitHub |
|---|---|---|
| File used | `.gitlab-ci.yml` | `.github/workflows/ci.yml` |
| Needs | The container registry turned on, and a runner of type `docker` with `privileged = true` | Nothing |
| Image | `registry.myhomelab.local/jerem/it-factory:1.0d` | `ghcr.io/your-name/it-factory:1.0d` |
| Password for the server | Settings, Repository, Deploy tokens, with `read_registry` | A personal token with `read:packages` |

1. Push the tag `v1.0d`. The pipeline tests the code, then makes the image `1.0d`.
2. On the server, if the registry's certificate comes from your PKI:
   ```bash
   sudo mkdir -p /etc/docker/certs.d/registry.myhomelab.local
   sudo cp my-root-ca.crt /etc/docker/certs.d/registry.myhomelab.local/ca.crt
   ```
3. Do steps 1 to 4 of Part 1. In `/opt/it-factory/.env`, remove the `#` in front of `ITFACTORY_IMAGE`, and write the address of the image.
4. Instead of step 5:
   ```bash
   sudo docker login registry.myhomelab.local
   cd /opt/it-factory
   sudo docker compose pull app
   sudo docker compose up -d --no-build
   ```

For an update, change the version in `.env` and run the last three lines again.

---

# Git: keys, projects and copies

## Three copies of the code

| Copy | Where | Who changes it |
|---|---|---|
| Your PC | `C:\Users\jerem\Documents\NUTANIX\it-factory\it-factory`: one repository with the whole history (step 2.2) | You. A new version comes in as a bundle pulled into `main` |
| GitLab | `git@gitlab.myhomelab.local:jerem/it-factory.git` | Only your pushes |
| The server | `/opt/it-factory` | Nobody by hand: it reads GitLab with a read-only key, or takes the updates you signed, through **Maintenance, Updates** |

A new version always goes the same way: **bundle → your PC → GitLab → the server**, or **bundle → your PC (signed) → Maintenance, Updates**, with a push to GitLab so that it stays in step. On all three, `git log --oneline -1` shows the same line when they are in step.

## SSH keys

### Your PC's key

It lets you push. Make it once per PC. In Git Bash on Windows, or a terminal on Mac or Linux:

```bash
ls ~/.ssh/id_ed25519.pub || ssh-keygen -t ed25519 -C "jeremie.moreau@dev01"
cat ~/.ssh/id_ed25519.pub
```

In GitLab: your avatar, **Edit profile, SSH Keys, Add new key**. Paste the line, then:

```bash
ssh -T git@gitlab.myhomelab.local
```

**Expected:** `Welcome to GitLab, @jerem!`

### The server's key

It only reads one project. This is [step 2.3](#step-2-put-the-code-on-gitlab-or-github): the key `/root/.ssh/it-factory`, added to the project in **Settings, Repository, Deploy keys** with write access **off**.

- **It must be enabled on this project.** In **Deploy keys**, it must be in the **Enabled deploy keys** tab. In **Privately accessible deploy keys**, press **Enable**. A new project needs it again.
- **Compare it with GitLab:** `sudo ssh-keygen -lf /root/.ssh/it-factory.pub` shows `SHA256:…`, which must be the one GitLab shows for the key.
- **Git on the server uses it** through `sudo git -C /opt/it-factory config core.sshCommand 'ssh -i /root/.ssh/it-factory'`, set in [step 3](#step-3-copy-the-code-to-the-server).

### Your signing key

It signs the updates you install from the browser ([Install updates from the browser](#install-updates-from-the-browser)). It is an SSH key too, but a separate one: `~/.ssh/it-factory-release`, made by `bash scripts/sign-update.sh --new-key`. It is never sent to GitLab or to the server; the server only holds its public part, in `/etc/it-factory/update-signers`.

- **What it signs:** a tag `release-1.3` on the version `v1.3`. `sign-update.sh` makes the tag, then the file to upload. Push the tag to GitLab with the version, as in the commands above.
- **A new key,** if the old one is lost or someone else may have it: `mv ~/.ssh/it-factory-release ~/.ssh/it-factory-release.old`, then `bash scripts/sign-update.sh --new-key` and `--server-line`, and paste the line on the server. The old key no longer works from that moment.
- **Several people:** each makes their own key, and each line goes in `/etc/it-factory/update-signers`, one per line (`sudo tee -a` instead of `sudo tee`).

### When GitLab asks for a password

GitLab never needs a password over SSH: a password prompt means it refused the key. To see why:

```bash
sudo ssh -T -v -i /root/.ssh/it-factory -o IdentitiesOnly=yes git@gitlab.myhomelab.local 2>&1 | grep -E "Connecting to|Offering|Authentications that can continue|remote software version"
```

| You see | Cause and solution |
|---|---|
| `Offering public key: /root/.ssh/it-factory`, then `Authentications that can continue: publickey,…,password` | GitLab does not know this key, or it is not enabled on this project. See the server's key above |
| No `Offering public key` line | The key file is not there. `sudo ls -l /root/.ssh/it-factory*` |
| `Connecting to … port 22` and GitLab uses another port, such as 2222 | GitLab runs in Docker with its SSH on another port. Add `-p 2222` to the test, and write the address as `ssh://git@gitlab.myhomelab.local:2222/jerem/it-factory.git` |
| `Too many authentication failures` | SSH tried other keys first. Keep `-o IdentitiesOnly=yes` |
| `Host key verification failed` | GitLab was reinstalled and has a new identity. `sudo ssh-keygen -R gitlab.myhomelab.local`, then test again and accept it |

## Start a new GitLab project

1. **New project, Create blank project**, private, **without** "Initialize repository with a README".
2. On your PC, in your `it-factory` folder:
   ```bash
   git remote add origin git@gitlab.myhomelab.local:jerem/it-factory.git
   git push -u origin main --tags
   ```
   `remote origin already exists`: write `git remote set-url origin` instead of `git remote add origin`.
3. Add the server's key to the project, as above.

**GitLab created a README anyway?** The push says `rejected … (fetch first)`. Check that GitLab holds only that README:

```bash
git fetch origin
git log --oneline origin/main
```

One line, such as `Initial commit`: replace it. GitLab protects `main` against that, so allow it for a minute: **Settings, Repository, Protected branches**, on `main`, turn on **Allowed to force push**. Then:

```bash
git push -uf origin main
```

Turn **Allowed to force push** off again. More than one line: stop, and do not force anything: it would delete those commits.

**Never pull an older project into a new one.** Git mixes both histories into one merge commit. If it happened, put `main` back on the version and push it again, with force push allowed for a minute:

```bash
git reset --hard v1.0d
git push -f origin main
```

## Keep the copies in step

**See where your PC is:**

```bash
git status -sb
```

| First line | Meaning | Do |
|---|---|---|
| `## main...origin/main` | Same as GitLab | Nothing |
| `## main...origin/main [ahead 2]` | Your PC has 2 commits GitLab does not have | `git push` |
| `## main...origin/main [behind 1]` | GitLab has a commit your PC does not have | `git pull --no-rebase` |
| On the server, `## main...origin/main [ahead 3]` | An update from the browser that you did not push to GitLab | On your PC: `git push origin main --tags` |
| `## main...origin/main [ahead 19, behind 1]` | Both changed | Look first: `git log --oneline main..origin/main` |
| `## main` alone | Your folder does not know GitLab | `git remote add origin git@gitlab.myhomelab.local:jerem/it-factory.git`, then `git fetch origin` |

**A new version:** pull its bundle into `main`, as in [Each new version](#each-new-version). Never replace the folder with a handover or a zip: they have no GitLab address, and `git push` then says `No configured push destination` (add the address back as in the last line of the table).

**On the server**, never change files in `/opt/it-factory`. If `git pull` says that local files would be overwritten, or after a forced push on GitLab:

```bash
cd /opt/it-factory
sudo git fetch origin
sudo git reset --hard origin/main
sudo git log --oneline -1
```

`.env` and `backups` are not part of the code: this keeps them.

**The project moved or got a new name:**

```bash
git remote set-url origin git@gitlab.myhomelab.local:jerem/NEW-NAME.git
```

On your PC, then on the server with `sudo git -C /opt/it-factory remote set-url origin …`. Enable the server's key on the new project too.

## Delete

**A GitLab project:** **Settings, General, Advanced, Delete project**. If GitLab then says the name is still taken, it waits before removing it: give the new project another name, or rename the old one before deleting it.

**IT Factory itself, to install it again from the start** (2.5c). `scripts/clean.sh` takes it off a server: the containers, the database, the images, `/opt/it-factory` with its backups, `/etc/it-factory` with the master key, the services, the moving address and the firewall rule of Flow logs. **The database goes for good.** It keeps what a new install needs: Docker and `/data`, all of `/root/.ssh` (the Git key and GitHub's host key), the public line of your signing key, the tuning of Rocky Linux, the preparation of the VM, and your image and PyPI mirrors, copied to `/root/it-factory-mirrors.env`. Connect to the server by its own name, not by the moving address: that one goes away when IT Factory stops, and the script refuses to run through it.

See what it would do first. This changes nothing:

```bash
cd /opt/it-factory
sudo bash scripts/clean.sh --dry-run
```

Then the same without `--dry-run`, alone on its line. It asks for the name of the server, and stops when you press Enter:

```bash
sudo bash scripts/clean.sh
```

**Check:** `IT Factory is gone from …`, then the lines to install it again, also kept in `it-factory-redeploy.txt` in your home folder. Your shell may be in a folder that is gone: `cd ~` first.

**The copy on the server only.** Its folder holds `.env` and the backups, and IT Factory runs from it. Save them, stop IT Factory, and leave the folder before deleting it: a shell inside a deleted folder gives `getcwd: cannot access parent directories`, and Git fails there.

```bash
cd /opt/it-factory
sudo docker compose down
sudo cp -a .env /root/it-factory.env.save
sudo cp -a backups /root/it-factory-backups.save
cd /
sudo rm -rf /opt/it-factory
```

`docker compose down` without `-v` keeps the database. To install again: [step 3](#step-3-copy-the-code-to-the-server), then put `.env` back with `sudo cp -a /root/it-factory.env.save /opt/it-factory/.env`, and `sudo docker compose up -d --build`. The master key stays in `/etc/it-factory`: never delete it while you need the data.

---

# Help

First look here:

```bash
cd /opt/it-factory
sudo bash scripts/check.sh
sudo docker compose logs --tail 50 app
```

| Problem | Cause and solution |
|---|---|
| `no configuration file provided: not found` | You are in another folder. Run `cd /opt/it-factory` first |
| `Keepalived refused /etc/keepalived/keepalived.conf` | From 2.3a to 2.4e, `setup.sh` wrote a VRRP password of 12 characters, and Keepalived takes 8 at most. Install 2.4f, or keep the first 8 characters and run the script again: `sudo sed -i -E 's/^(VIP_PASS=.{8}).*/\1/' /etc/it-factory/vip.conf && sudo bash scripts/setup.sh` |
| Docker does not start | Do the [repair](#docker-does-not-start) below |
| `git clone` on the server asks for a password | The server has no key, or GitLab does not know it. Do step 2.3 |
| `git clone` on the server says that the project could not be found | Its address is wrong: do step 3.1. Or the key of step 2.3 is not in this project |
| `git push` is refused | See the table in step 2.2 |
| `Permission denied`, and `sudo ausearch -m avc -ts recent` shows something | SELinux blocked it. Do not turn SELinux off. Files you moved from another place: `sudo restorecon -Rv /opt/it-factory`. A folder of the server used by a container: add `:z` after its name |
| `The master key does not match this database` | The key was replaced. Put back the one saved in step 4 |
| `The master key file ... exists but IT Factory may not read it` | Run `sudo bash scripts/setup.sh`: it corrects the rights |
| `This database was upgraded by a newer version` | See [Go back to the old version](#go-back-to-the-old-version) |
| Test connection: `its name is unknown to the DNS` | The server does not use your DNS. Check with `getent hosts dc01.myhomelab.local` |
| Test connection: `its certificate is not signed by a trusted CA` | Publish the CA that signed the domain controllers, as in step 6.3, or press **Look at its certificates** (2.4f) and publish it there. Until 2.4e a directory also needed the Root CA, even when **Trust the CA of a server** said *Calls to it will work*: publish the Root CA too, or install 2.4f |
| Test connection: `The server answered 500.` | From 2.2 to 2.4e, Test connection of a directory and its line in the list failed as soon as the directory had a server. Install 2.4f. Before that, press **Save directory** without testing, then check that **Groups and rights** shows your groups |
| Test connection: `its certificate is for another name` | Use the full name of the domain controller, not its IP address |
| Test connection: `it does not answer` | Port 636 is closed, or the domain controller has no certificate. Check with `openssl s_client -connect dc01.myhomelab.local:636` |
| `Your account is not in a group that may use this application` | Add the person to a group, then they sign in again |
| Someone changed group, but their rights did not change | Groups are read at sign-in. They sign out and in again |
| No one can sign in any more | Use the emergency account. If its password is lost, do step 6.1 again |
| `Too many wrong passwords` | Wait 15 minutes. For the emergency account, step 6.1 removes the pause |
| `port is already allocated` at start | Something else uses port 80 or 443. Change `HTTP_PORT` and `HTTPS_PORT` in `.env`, then `sudo docker compose up -d` |
| `git pull` says that local files would be overwritten | Someone changed a file in `/opt/it-factory`. `sudo git stash`, then try again |
| The build stops on `429 Too Many Requests`, from `registry-1.docker.io` | Docker Hub limits the downloads of your network: [Docker Hub refuses](#docker-hub-refuses-429-too-many-requests) |
| The build cannot download Python packages | The server has no Internet access. In `.env`, use your own mirror: `PIP_INDEX_URL`, `BASE_IMAGE`, `POSTGRES_IMAGE` |
| `No matching distribution found for pyvmomi==8.0.3.0.1` | A Dockerfile of 2.4a to 2.4d: install 2.4e or later. With 2.4e or later, your mirror lacks the source package of pyVmomi, or `setuptools` or `wheel` |
| `denied` when pulling the image, option B | `sudo docker login` again, with a token that can read the registry |
| `Someone must agree before you see this password` | The account needs approval. Press **Ask for access**, then wait for an answer in **Approvals** |
| A user does not see an account | It is for **Some teams**, and the user is in none of them. Groups are read at sign-in: they sign out and in again |
| `Ping is not allowed on this server` after a scan | The container was started without the setting of step 13. Run `sudo docker compose up -d --force-recreate app`. Ports were still tried |
| `Scans are limited to a /22` | Split the subnet in smaller ones, or scan it from the parts you use |
| Every address of a scan shows `No DNS name`, with version 1.0d or older | The lookups ran out of time behind the pings on a server with few CPUs. Update to 1.0e, then **Scan now** again |
| A scan shows `No reverse DNS (PTR) record for this address` | The DNS that the server uses has no reverse record for that address. Add it in the reverse zone: FreeIPA `ipa dnsrecord-add 10.10.10.in-addr.arpa. 100 --ptr-rec=ipa01.myhomelab.local.` (create the zone first with `ipa dnszone-add --name-from-ip=10.10.10.0/24` if needed); Windows `Add-DnsServerResourceRecordPtr -ZoneName 10.10.10.in-addr.arpa -Name 100 -PtrDomainName ipa01.myhomelab.local`. Then **Scan now** again |
| A scan says `The DNS says …` and `Check the DNS` | The reverse record names another machine than Environments does. Correct the one that is wrong |
| `git push`: `No configured push destination` | Your folder does not know GitLab, usually after replacing it with a zip. See [Keep the copies in step](#keep-the-copies-in-step) |
| `git push`: `rejected … (fetch first)` or `non-fast-forward` | GitLab has commits your PC does not have. See [Start a new GitLab project](#start-a-new-gitlab-project) and [Keep the copies in step](#keep-the-copies-in-step) |
| `You are not allowed to force push code to a protected branch` | Allow force push for a minute, as in [Start a new GitLab project](#start-a-new-gitlab-project) |
| `ssh` or `git` asks for a password for `git@gitlab…` | GitLab refused the key. See [When GitLab asks for a password](#when-gitlab-asks-for-a-password) |
| `git status` or `git pull` lists `scripts/*.sh` as changed, and `git diff` shows only `old mode 100755` / `new mode 100644` | Windows cannot keep the "executable" flag. `git config core.filemode false` in your folder. Packages from 1.0e on come with it |
| `getcwd: cannot access parent directories` | Your shell is in a folder that was deleted. Run `cd /` and start again |
| **Maintenance, Updates** says **Not installed** | Do [Install updates from the browser](#install-updates-from-the-browser). On Kubernetes, update with Helm instead |
| Updates: `It is not an IT Factory update`, or `not signed yet` | Upload the `-signed.bundle` made by `sign-update.sh`, not the `.update` file I send |
| Updates: `Not signed by an allowed key` | `sudo cat /etc/it-factory/update-signers` must show your key, exactly as printed by `bash scripts/sign-update.sh --server-line` on the PC that signed |
| Updates: `It needs an earlier update first` | The server is older than the version the file continues from. Install the missing version first, from the page or with `git pull` |
| Updates: `It does not continue from the version in use` | The code on the server was changed by hand. Put it back on GitLab's version, as in [Keep the copies in step](#keep-the-copies-in-step) |
| Updates: the page waits and nothing happens | The updater is not running. `sudo systemctl status it-factory-updater.path`, then `sudo journalctl -u it-factory-updater -n 50 --no-pager` |
| Updates from the page: every version goes back, with `did not pass its checks` and no reason after it | The updater is older than IT Factory, because the server was updated with git pull: `sudo bash scripts/install-updater.sh`, then install again |
| Running tasks: an install says **Running** at its last step for ever (before 2.6j) | It ended, and going back did not pass its checks. Update to 2.6j. Before that: `sudo sed -i 's/"state": "broken"/"state": "failed"/' /var/lib/it-factory-updates/status/*.json` |
| Library: `Type the full version` | A version has all its numbers: `18.6`, not `18`. Choose it in the list |
| DevOps tools, in 2.7a: `the vault account, or its password for this environment, is not in the vault any more` while the account is there | The tool has an environment, and the account one password for every environment. Set **Environment** to **None** in the tool, or install 2.7b |
| Live monitoring: **No answer** on a source, with `401` or `the user name or the password` (2.7c) | The account of this component, in the vault: its password was changed, or it is locked. Correct it, then **Look now** in **Administration, Live monitoring** |
| Live monitoring: **Not given, audits** (or alerts, events) (2.7c) | The role of the account in Prism Central does not show them. Give it **Prism Viewer** there. The rest is read |
| Live monitoring: a VM has no curve (2.7c) | It is stopped, or it was made less than 10 minutes ago. On ESXi, the vCenter of its cluster must be in Components |
| A machine for nkp: `The SSH key of … is not the one that was accepted` (2.7d) | The VM was made again, or another machine has its address. Nothing was sent. If you made it again: **Take it away**, **Add a machine**, and compare the new fingerprint (step 71) |
| A machine for nkp stays **Busy** (2.7d) | Open the change in **Kubernetes**: its last lines say where the job is. **Stop its job** on the page of the machine, then **Clean it**, and send the change again. A machine that was restarted loses its job: the change says that it stopped |
| New NKP cluster: the check **Nothing answers there** is red (2.7d) | The address answers: a machine that Network does not know uses it. Take another address, and add this one in Network (step 72) |
| Library: **This link ended on** (2.7d) | The links of the Nutanix portal work for some hours. Take a new one there (step 73) |
| DevOps tools: `This address is not an AWX` | The address answers, but not as this tool does. Open it in a browser: a proxy or a sign-in page may stand before it |
| Updates: the new version failed, and going back failed too | IT Factory may be down. Put back the version that worked and the backup the page named: `cd /opt/it-factory`, `sudo git reset --hard v1.0f`, `sudo docker compose up -d --build`, `sudo bash scripts/restore.sh backups/THE-FILE-THE-PAGE-NAMED.dump`, `sudo bash scripts/check.sh` |
| A Prism Central has nodes and CVMs of its own, with its name in theirs (`blanchefleur-1-pc-blanchefleur`) | A reading of 2.6a or before took it for a cluster while it did not answer. Its page, **Remove these copies** (2.6b): the clusters keep their own nodes, and nothing changes in Prism Central |
| IT operations: `… only reads on …: its role there is Prism Viewer` | The account chosen is the one of the readings. **IT operations, Settings**: choose the one with the role **Prism Admin** (2.6b) |
| A cluster keeps another environment than its Prism Central (2.6c) | It was typed on the cluster, so it is its own. To let the Prism Central give it again: **Edit** the cluster, **Environment** **Not set**, **Save**, then read the Prism Central |
| A version stays on a component though LCM no longer lists it (2.6c) | It was typed by hand. Take it off in **Edit**, **Versions** |
| First start, NDB: `… did not open with this account: NDB refused the user name or the password.` (2.6c) | Nothing was added. Check the account in NDB (a local user of NDB, or a directory user it knows), then **Read it, then add it** again |
| First start, Nutanix Central: `Choose the Prism Central it runs on.` (2.6c) | Add that Prism Central first, in the step above |
| A menu is gone for everybody (2.6d) | The red team closed it (**Red button**), or its group is **Hidden** in Menus and groups. A member of the red team sees which |
| The red page for everybody, and no member of the red team can sign in (2.6d) | On the console of the server, as root: `cd /opt/it-factory && sudo bash scripts/red.sh open` |
| `This site can't be reached` on the moving address, while `check.sh` says HTTPS answers (2.6d) | The moving address is not in the subnet of the server: `ip -br addr` shows two subnets on the card. `sudo bash scripts/ha.sh vip` with a free address of the server's subnet, then point the DNS name to it |
| A phone code is refused for about 45 seconds after it appears (2.6d) | The phone is ahead of the server by more than 30 seconds. `date -u +%T` on the server, `chronyc tracking`: if the server is right, set the time of the phone to automatic |
| A Prism Central shows as an AHV cluster, with the categories Nutanix, AOS, AHV (2.6d) | Its type was set so before: 2.6d sets it to Prism Central at its next reading (**Read now**). Then **Remove these copies** on its page, if nodes show under it |
| Running tasks: a reading of vCenter says **longer than usual** (2.6d) | It goes on: the Web Services part (hosts, switches, port groups) is long on a large vCenter. Its step says where it is |
| Clean up: `Prism Central answered 500 when asked to delete NTNX_…_ctr`: `referenced by a resource group` (before 2.7b) | This container is the storage of your Nutanix Files server: nothing was deleted, and nothing is to do. It goes with the file server. 2.7b does not offer it any more, and remembers for 30 days any container that Prism Central refused |
| Clean up: `Prism Central answered 500 when asked to delete msp-…` or `objects…`: `referenced by a resource group` (before 2.6d) | These containers are your Objects store's: nothing was deleted. 2.6d does not offer them any more, nor a container whose size is not read |
| VMs with the category DNS in Environments (2.6d) | Given by a scan before 2.6d: the first start of 2.6d takes it off, once your DNS servers answer. Is your domain in **Administration, DNS**? |
| IT operations: `Prism Central refused to delete …: the account that writes may not do it` | The role of that account in this Prism Central. Give it **Prism Admin** there (**Admin Center, IAM, Authorization Policies**), **Test it**, then **Write it again** on the change |
| `sign-update.sh`: `Your folder has no version 2.5f` | Give it the file: `bash scripts/sign-update.sh /c/Users/jerem/Downloads/it-factory-2.7f.update` |
| `sign-update.sh`: `error: Load key … incorrect passphrase` | The passphrase of your signing key. If it is lost, make a new key ([Your signing key](#your-signing-key)) |
| `the database cannot connect out` is a PROBLEM in check.sh | Docker is too old to remove the server's address from the internal network. Update Docker, then `sudo docker compose down` and `sudo docker compose up -d` |
| `standby.sh send`: `Not sent: Permission denied (publickey)` | On server B, `standby.sh receiver` was not run with the line of this server A, or it was run again since. Run it again on B and paste the line of `sudo cat /root/.ssh/it-factory-standby.pub` |
| `standby.sh send`: `Host key verification failed` | Server B was reinstalled. On A: `sudo bash scripts/standby.sh sender` again, and check the key |
| `replica.sh standby`: `could not connect … no pg_hba.conf entry` | The address of server B given on A is not the one B uses to reach A. On A: `sudo bash scripts/replica.sh primary` again, with the address B really has |
| `replica.sh standby`: `certificate verify failed` | The block pasted on B is not the certificate of A, or the address of A given on B differs from the one in it. Paste the block again, and use the same address |
| `replica.sh status` on A: `slot … waiting for server B`, and check.sh: `no replica connected` | Server B is stopped, or was away longer than 10 GB of changes. Start it; if it does not catch up: on B, `sudo bash scripts/replica.sh standby` again |
| Replication page: `PostgreSQL hides the details from the it-factory user` | With your own PostgreSQL: `GRANT pg_monitor TO itfactory;` as a superuser |
| `Export to S3 failed: The clock of this server and the clock of the S3 endpoint differ` | Set the time with NTP on the server ([Step 16](#step-16-phone-codes-mfa-optional)) |
| A page says `IT Factory is on itf-2 now` | With two servers, the other one took the work (2.5f). Open IT Factory by its name. To make this server follow: **Deployment and recovery**, **Bring it back**. Only if the other one is lost for good: [6.3](#63-add-one-server-way-2), `take-work` |
| Restore to any minute: `The bucket did not take the last one` | Objects does not answer, its keys changed, or the bucket is full. PostgreSQL keeps the changes and sends them when it answers again. `sudo bash scripts/pitr.sh status`, then Maintenance, Logs |
| Restore to any minute: `The image of PostgreSQL with pgBackRest could not be built` | The server does not reach the Debian packages of PostgreSQL (`apt.postgresql.org`, `deb.debian.org`). Give in `.env` a copy of the image whose sources point to your mirror: `POSTGRES_BASE` |
| `Export to S3 failed: … not signed by a trusted CA` | Publish the CA of Objects in **Certificates**: [Step 26](#step-26-trust-the-ca-of-a-server-optional) |

## Docker Hub refuses: 429 Too Many Requests

Docker Hub counts the downloads of people who are not signed in by public address: 100 in 6 hours, so for your whole network together. Nothing is wrong on the server. Docker publishes the same official images on Amazon ECR Public too. First, download the two images from there:

```bash
cd /opt/it-factory
sudo docker pull public.ecr.aws/docker/library/python:3.13-slim
sudo docker pull public.ecr.aws/docker/library/postgres:18
```

When both are there, tell IT Factory to use them, then build:

```bash
sudo sed -i -E '/^(BASE_IMAGE|POSTGRES_IMAGE)=/d' .env
echo 'BASE_IMAGE=public.ecr.aws/docker/library/python:3.13-slim' | sudo tee -a .env
echo 'POSTGRES_IMAGE=public.ecr.aws/docker/library/postgres:18' | sudo tee -a .env
sudo docker compose up -d --build
```

The next updates use them too. If your network does not let Amazon through, sign in to Docker Hub with a free account (200 downloads in 6 hours, for you alone): run `sudo docker login` alone, open the link it shows on any computer (the server has no browser), confirm the code, then build again. Copies of the two images in your own registry need neither.

## Docker does not start

```bash
sudo dnf install iptables-nft &&
sudo systemctl restart firewalld &&
sudo systemctl reset-failed docker.service &&
sudo systemctl start docker.service &&
sudo docker -H unix:///var/run/docker.sock info
```

If it still fails, add the missing kernel modules and restart the server once:

```bash
sudo dnf install -y kernel-modules-extra
sudo reboot
```

Still not? This line gives the real reason:

```bash
sudo journalctl -u docker -b --no-pager | grep 'failed to start daemon' | tail -1
```

If `systemctl status docker` says `Dependency failed`, `/data` is not mounted: Docker waits for it on purpose (step 1.0). Look at the disk, then start Docker again:

```bash
lsblk -o NAME,SIZE,LABEL,MOUNTPOINT
sudo mount /data && sudo systemctl start docker
```

If `sdb` no longer shows, put the disk back on the VM in Prism; if it is lost, install a new disk with step 1.0 and restore the last backup ([Test 7](#test-7-the-backup-works)).

## Where things are

| What | Where | In the backup? |
|---|---|---|
| Master key | `/etc/it-factory/master.key` | **No. Save it yourself** |
| Settings of the server | `/opt/it-factory/.env` | No |
| Everything people enter | Docker volume `it-factory_db18` (PostgreSQL 18), in `/data/docker/volumes` on the second disk | Yes |
| Address of the database after migration 1 | Docker volume `it-factory_data`, encrypted | No |
| Nightly backups | `/opt/it-factory/backups`, on the system disk | |
| Categories, component types, their main names and icons | In the database | Yes |
| Update files and the answers of the updater | `/var/lib/it-factory-updates` | No |
| Restore to any minute (2.5f): the bucket, its keys and the key of its encryption | `/etc/it-factory/pitr-repo.env` and `/etc/it-factory/pgbackrest/`, root only; sealed in the database; in the break-glass file | The sealed copy. **Keep the break-glass file** |
| The way of the database to that bucket, one or two servers (2.5f) | `/etc/it-factory/compose-pitr.yml`, listed in `COMPOSE_FILE` of `.env` | No: made when it is turned on |
| The database of a server that came back (2.5f) | `/opt/it-factory/backups/aside-….dump`, on that server | No |
| Keys that may sign updates | `/etc/it-factory/update-signers` | No |
| The updater and its settings | `/usr/local/sbin/it-factory-updater`, `/etc/it-factory/updater.conf` | No |
| Your signing key | `~/.ssh/it-factory-release`, on your PC | **No. Save it yourself** |

## Commands

| To | Command, in `/opt/it-factory` |
|---|---|
| Stop, start | `sudo docker compose stop`, `sudo docker compose up -d` |
| See what happens | `sudo docker compose logs -f app` |
| New emergency password | `sudo docker compose exec app python -m itfactory set-emergency-password` |
| Turn the emergency account off | `sudo docker compose exec app python -m itfactory set-emergency-password --off` |
| Install the updater, or remove it | `sudo bash scripts/install-updater.sh`, `sudo bash scripts/install-updater.sh --remove` |
| What the updater did | `sudo journalctl -u it-factory-updater -n 50 --no-pager` |
| Restore to any minute (2.5f) | `sudo bash scripts/pitr.sh status` |
| The servers, the moving address | `sudo bash scripts/ha.sh servers`, `sudo bash scripts/ha.sh status` |
| Every other command | `sudo docker compose exec app python -m itfactory --help` |

> **Never run `docker compose down -v`.** The `-v` deletes the database.
