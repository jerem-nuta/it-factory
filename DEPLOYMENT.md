# Strongbox: deployment, testing and migrations

Version 1.0c, for Rocky Linux 10, Docker and PostgreSQL 18, with the code on your local GitLab or on GitHub. A new server is installed fresh, as below. Already on 1.0b? Go to [Install a new version](#install-a-new-version) instead.

| Part | What it does | Time |
|---|---|---|
| [Read this first](#read-this-first) | Decisions, warnings, what is not tested yet | 5 min |
| [Part 1. Deployment](#part-1-deployment) | From an empty Rocky server to a working Strongbox | 1 h |
| [Part 2. Testing](#part-2-testing) | Proves that it works and that it is safe | 45 min |
| [Part 3. Updates](#part-3-updates) | Install a new version, or go back to the old one | 10 min |
| [Part 4. Migrations](#part-4-migrations) | To your own PostgreSQL, another server, or Kubernetes | 20 to 60 min |
| [Help](#help) | Problems and their solutions | |

---

# Read this first

## Three things you cannot undo

1. **If you lose the master key, you lose every password.** It is one small file on the server, `/etc/strongbox/master.key`. Nobody can recover it. You save a copy in [step 4](#step-4-create-the-key-and-the-settings).
2. **Never keep the master key and the database backups in the same place.** Together they open everything. Apart, each one is useless.
3. **Before every update, make a backup.** Going back to an older version needs it ([Part 3](#part-3-updates)).

## Decisions made for you

| Subject | Decision | Why | To change it |
|---|---|---|---|
| Code | On your local GitLab. GitHub works the same way. | You asked for either. | [Step 2](#step-2-put-the-code-on-gitlab-or-github) |
| Installation | The server copies the code from Git and builds the image itself. | Nothing else to install: no registry, no runner. | [Option B](#option-b-the-image-comes-from-a-registry) |
| Database | PostgreSQL 18, in a container next to Strongbox. Its files are in `/var/lib/postgresql/18/docker`, on the Docker volume `strongbox_db18`. | Simplest start. | [Migration 1](#migration-1-to-your-own-postgresql-server) |
| Sign-in | Active Directory, two servers, always encrypted. | You asked for it. | [Step 7](#step-7-connect-active-directory) |
| One directory per person | Someone who signs in through Active Directory **and** Authentik is two different people for Strongbox, with separate secrets and IP addresses. | Otherwise whoever manages Authentik could act as anyone. | Choose one for each person |
| Emergency account | On. It is the only local account. | You still get in if Active Directory is down. Every use is recorded. | `set-emergency-password --off` |
| SELinux | Stays on, and Docker uses it. | If someone breaks into a container, the rest of the server stays out of reach. Docker leaves this off unless you ask. | [Step 1.2](#step-1-prepare-the-server) |
| HTTPS | Self-signed at first, then your own certificate. | It works at once. | [Step 8](#step-8-install-your-https-certificate) |
| Certificates | An admin signs requests by hand on the Windows PKI. | Safe and simple. Automatic signing can come later. | |
| Dependency map | Everyone sees it. Only admins add and change components, also in Network. | You asked for it. | Hide a component: choose **Admins only** |
| Teams | A team is one or more directory groups. Being in a team also gives the User right. | Access by team, without new groups for each right. | [Step 12](#step-12-teams-approvals-and-projects-optional) |
| Approvals | An account can need someone's agreement before its password opens: admins, or the team you choose. Nobody approves their own request, and admins never need to ask. | Four eyes on the most sensitive passwords. | Edit the account |
| Managers | A third right, given to a directory group in **Groups and rights**, next to Admin and User. Admins and users who are also in that group get it too. A group with only this right lets its members sign in as users. | Critical projects need people who answer for dates, who are not always admins. | [Step 12](#step-12-teams-approvals-and-projects-optional) |
| Project dates | Written MM/DD/YYYY and picked in Strongbox's own calendar. Every project has a start and an estimated due date, changed at once by its owner and the admins. Only managers mark a project critical; a critical project gets a due date that managers change at once, and that others ask to change in **Approvals**. | Firm dates only where they matter, under the managers' control. | |
| Encryption in the database | Passwords and keys, and also user names (people and service accounts), display names, Activity, project history, links and files, API calls, certificates and requests. Host names, IP addresses and subnets stay readable. | A stolen database or dump is useless without the master key. | |
| Projects | Admins create them; users ask for them in **Approvals**. Each project has an owner (a person or a team) and an admin. | Track work next to the accounts and servers it touches. | |
| Subnet scan | Ping and the usual ports of each family, inside the subnet only, at most a /22. It never frees or overwrites an address. | Find what is already in use. | Admins change the ports on the subnet page |
| Wrong passwords | Five, then a 15 minute pause. | Stops guessing. If Active Directory locks accounts after more than five, Strongbox always pauses first. | |

## What is tested, and what is not

| Tested | Not tested yet |
|---|---|
| The application, with 328 automated tests and checks in a real browser for sign-in, vault, map (clusters, nodes, switch ports, focus, new tabs), teams, approvals, projects, critical projects, subnet import and scan. My workspace has PostgreSQL 16 only: GitLab and GitHub run the same tests on PostgreSQL 18 at each push | Your own Active Directory. I used a Samba one: nested groups, two servers, disabled accounts |
| Every Docker command of this guide: install, go back, backup, restore, move | The official images `python:3.13-slim` and `postgres:18`. My workspace cannot download them, so I used equivalents. PostgreSQL 18 itself: run Part 2 on your server |
| SAML and OpenID Connect, with a provider played by the tests, including forged answers | Your Authentik, your Windows PKI, your GitLab, a real Rocky Linux 10 server and its SELinux |
| API forms, with a pretend API server | Real Nutanix, Harbor and Proxmox servers |
| The Kubernetes files, checked against the official Kubernetes description | A real Kubernetes cluster |

**So: do Part 2 before you put real passwords in it.**

## Names used in this guide

Replace them with yours.

| What | In this guide |
|---|---|
| Address of Strongbox | `strongbox.myhomelab.local` |
| Rocky server | `192.168.1.60` |
| GitLab project | `gitlab.myhomelab.local`, `jerem/strongbox` |
| Domain controllers | `dc01.myhomelab.local`, `dc02.myhomelab.local` |
| Service account in Active Directory | `svc-strongbox` |
| Groups | `GG-Strongbox-Admins`, `GG-Strongbox-Users`, and `GG-Strongbox-Managers` for critical projects |

---

# Part 1. Deployment

## Step 1. Prepare the server

**Where:** the Rocky Linux 10 server.

The VM needs 2 CPUs, 4 GB of memory and 30 GB of disk. On Proxmox, set its CPU type to `host`: Rocky Linux 10 needs a recent processor.

**1.1 Install Docker.** The first line matters on Rocky Linux 10: without `kernel-modules-extra` and `iptables-nft`, Docker cannot set up its network and does not start.

```bash
sudo dnf install -y kernel-modules-extra iptables-nft git openssh-clients dnf-plugins-core openssl
sudo dnf remove -y podman runc     # they conflict with Docker; nothing happens if they are absent
sudo dnf upgrade -y
sudo reboot
```

```bash
sudo dnf config-manager --add-repo https://download.docker.com/linux/rocky/docker-ce.repo
sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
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

**1.2 Keep SELinux on, and let Docker use it.** Rocky Linux turns SELinux on by itself, but Docker does not use it for its containers unless you ask.

```bash
getenforce
ls /etc/docker/daemon.json
```

You see `Enforcing`, then `No such file or directory`. Now:

```bash
sudo mkdir -p /etc/docker
echo '{ "selinux-enabled": true }' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
```

> **If `daemon.json` already exists**, do not run the `echo` line: add `"selinux-enabled": true` inside the file instead.
>
> **If other containers already run on this server**, the setting applies to them too. Those that use a folder of the server need `:z` after its name, or they get `Permission denied`.

There is nothing else to set: the files of Strongbox already carry their SELinux label, and Docker may use any port.

**1.3 Give it a name.** On your Windows DNS server, in PowerShell:

```powershell
Add-DnsServerResourceRecordA -ZoneName myhomelab.local -Name strongbox -IPv4Address 192.168.1.60
```

**Check:**

```bash
sudo docker info --format '{{.SecurityOptions}}'
sudo docker run --rm hello-world
getent hosts strongbox.myhomelab.local dc01.myhomelab.local dc02.myhomelab.local
```

You see a line with `name=selinux`, then `Hello from Docker!`, then three addresses. There is nothing to open in the firewall: Docker opens ports 80 and 443 itself.

## Step 2. Put the code on GitLab or GitHub

**Where:** your PC, then the server.

**2.1 Create an empty project**, without a README.

| | Local GitLab | GitHub |
|---|---|---|
| Where | New project, Create blank project | New repository |
| Visibility | Private | Private |
| Address used below | `git@gitlab.myhomelab.local:jerem/strongbox.git` | `git@github.com:YOUR-NAME/strongbox.git` |

Is your address different? Use yours instead, here and in 2.2.

**2.2 Send the code.** Unzip `strongbox-1.0c.zip` on your PC and open `strongbox.code-workspace` with Visual Studio Code. The folder is already a Git repository with versions 1.0b and 1.0c in it. In **Terminal, New Terminal**:

```bash
git remote add origin git@gitlab.myhomelab.local:jerem/strongbox.git
git push -u origin main v1.0b v1.0c
```

| If it says | Then |
|---|---|
| `remote origin already exists` | Write `git remote set-url origin` instead of `git remote add origin` |
| `The project you were looking for could not be found` | The project does not exist, its address is different, or your account may not use it. `ssh -T git@gitlab.myhomelab.local` shows your account |
| `Permission denied (publickey)` | Your SSH key is not in GitLab. Add it there, in your preferences |

> **Your GitLab still holds an older Strongbox project?** For 1.0b, push to a new empty project (or rename the old one first): 1.0b starts a fresh history, and the server is installed fresh. From the next version on, updates go through [Install a new version](#install-a-new-version).

The master key, the `.env` file and the backups can never be pushed by mistake: `.gitignore` excludes them.

**2.3 Let the server read it.** Do not skip this: without it, step 3 asks for a password, and none works. On the server, create a key that can only read this project:

```bash
sudo mkdir -p -m 700 /root/.ssh
sudo ssh-keygen -t ed25519 -N '' -C strongbox-server -f /root/.ssh/strongbox
sudo cat /root/.ssh/strongbox.pub
```

Copy the line it prints into the project:

| Local GitLab | GitHub |
|---|---|
| Settings, Repository, Deploy keys, Add new key. Leave "Grant write permissions" **off**. | Settings, Deploy keys, Add deploy key. Leave "Allow write access" **off**. |

**Check:**

```bash
sudo ssh -T -i /root/.ssh/strongbox git@gitlab.myhomelab.local
```

Accept the server's fingerprint the first time. You see a welcome message, without being asked for a password. For GitHub, use `git@github.com`.

## Step 3. Copy the code to the server

**Where:** your PC, then the server.

**3.1** On your PC, in the same terminal as in 2.2. This prints the next command, with the address of your project in it:

```bash
echo "sudo git -c core.sshCommand='ssh -i /root/.ssh/strongbox' clone $(git remote get-url origin) /opt/strongbox"
```

**3.2** On the server, paste the line it printed. Then:

```bash
cd /opt/strongbox
sudo git config core.sshCommand 'ssh -i /root/.ssh/strongbox'
```

**Check:** `ls` shows `docker-compose.yml`, `Dockerfile` and `scripts`.

## Step 4. Create the key and the settings

**Where:** the server, in `/opt/strongbox`.

```bash
cd /opt/strongbox
sudo bash scripts/setup.sh strongbox.myhomelab.local
```

> **Save the master key now.** Show it with the command below, and keep a copy in a safe place that is not this server and not next to the backups.
>
> ```bash
> sudo cat /etc/strongbox/master.key
> ```

**Check:** the last line of the script starts with `Ready.` Running the script again is safe: it never replaces an existing key.

## Step 5. Start Strongbox

**Where:** the server, in `/opt/strongbox`.

```bash
cd /opt/strongbox
sudo docker compose up -d --build
```

The first time takes a few minutes.

**Check:** wait 30 seconds, then:

```bash
sudo bash scripts/check.sh
```

Every line starts with `OK`, and the last one is `Everything is fine.` Then check that SELinux protects Strongbox:

```bash
sudo docker compose exec app cat /proc/1/attr/current
```

You see `container_t` in the line. If you see `spc_t` instead, do step 1.2, then `sudo docker compose up -d --force-recreate`.

## Step 6. Sign in for the first time

**Where:** the server, then your browser.

**6.1** Create the password of the emergency account. It is shown once: save it.

```bash
cd /opt/strongbox
sudo docker compose exec app python -m strongbox set-emergency-password
```

**6.2** Open `https://strongbox.myhomelab.local`. Accept the browser's warning: the certificate is self-signed until step 8. Sign in as `emergency`.

**6.3** Publish your certificate authorities, so that Strongbox trusts your servers: **Administration, Certificates, Publish a certificate**. Choose the file, **For: Certificate authority**, **Publish**. Do it once for the Root CA and once for the Sub CA.

To get the files, on each CA server:

```powershell
certutil -ca.cert my-ca.cer
```

**Check:** both CAs are listed under **Published certificates**.

## Step 7. Connect Active Directory

**Where:** a domain controller, then your browser.

**7.1** Create the service account and the two groups, in PowerShell:

```powershell
New-ADUser -Name svc-strongbox -SamAccountName svc-strongbox -UserPrincipalName svc-strongbox@myhomelab.local -AccountPassword (Read-Host -AsSecureString "Password") -Enabled $true -PasswordNeverExpires $true -CannotChangePassword $true
New-ADGroup -Name GG-Strongbox-Admins -GroupScope Global
New-ADGroup -Name GG-Strongbox-Users -GroupScope Global
Add-ADGroupMember GG-Strongbox-Admins jeremie.moreau
```

This account only reads the directory. It needs no other right.

**7.2** In Strongbox: **Administration, Directories, Add directory, Active Directory**.

| Field | Value |
|---|---|
| Directory name | `myhomelab.local` |
| Server 1 | `dc01.myhomelab.local` |
| Server 2 | `dc02.myhomelab.local` |
| Method | LDAPS, port 636 |
| Certificate of the CA | Leave empty: you published it in step 6 |
| Account | `svc-strongbox@myhomelab.local` |
| Password | The one you just chose |
| Search base, user name attribute | Leave empty |

Press **Test connection**. Four lines must be green. Then **Save directory**.

**7.3** **Groups and rights** opens. Find `GG-Strongbox-Admins`, choose **Admin**. Find `GG-Strongbox-Users`, choose **User**. Press **Save rights**.

**Check:** sign out, and sign in with your own account. You see **Administration** in the menu. Keep the emergency password in a safe place: from now on you do not need it.

## Step 8. Install your HTTPS certificate

**Where:** your browser, then the Windows PKI server.

Strongbox asks for its own certificate with its own tool.

1. In Strongbox, **Certificates, Request a certificate**. FQDN: `strongbox.myhomelab.local`. Press **Send request**.
2. **Administration, Certificates**: press **Download request (CSR)** and copy the file to the PKI server.
3. On the PKI server:
   ```powershell
   certreq -submit -attrib "CertificateTemplate:WebServer" strongbox.myhomelab.local.csr strongbox.myhomelab.local.cer
   ```
4. Back in **Administration, Certificates**: choose the `.cer` file, press **Issue certificate**.
5. In **Certificates**, open `strongbox.myhomelab.local`. Download **Server + Sub CA + Root CA** and **Private key**.
6. **Administration, General settings, My own certificate**: choose the two files, press **Save settings**.
7. Delete the two files from your PC.

**Check:** close the browser and open `https://strongbox.myhomelab.local` again. There is no warning any more, as long as the PC trusts your Root CA.

## Step 9. Back up every night

**Where:** the server.

```bash
sudo tee /etc/systemd/system/strongbox-backup.service >/dev/null <<'EOF'
[Unit]
Description=Strongbox backup
[Service]
Type=oneshot
ExecStart=/usr/bin/bash /opt/strongbox/scripts/backup.sh
EOF
sudo tee /etc/systemd/system/strongbox-backup.timer >/dev/null <<'EOF'
[Unit]
Description=Strongbox backup, every night
[Timer]
OnCalendar=*-*-* 02:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now strongbox-backup.timer
sudo systemctl start strongbox-backup.service
```

It keeps the last 14 copies in `/opt/strongbox/backups`. Copy that folder to another machine, such as your NAS, but **never next to the master key**.

**Check:** `sudo ls -l /opt/strongbox/backups` shows one file with today's date.

## Step 10. Add Authentik (optional)

**Where:** your browser. Publish the CA of Authentik first, as in step 6.3.

1. In Strongbox: **Administration, Directories, Add directory, SAML**. Name: `Authentik`. Keep this page open: it shows two addresses.
2. In Authentik: create an application with a **SAML provider**.

| Authentik | Value |
|---|---|
| ACS URL | The **return address** shown by Strongbox |
| Audience | The **audience** shown by Strongbox |
| Service provider binding | Post |
| Signing certificate | Choose one, and keep **Sign assertions** on |

3. In Strongbox: **Metadata address** is `https://authentik.myhomelab.local/application/saml/APPLICATION-SLUG/metadata/`. Press **Test connection**, then **Save directory**.
4. **Groups and rights** opens. Type the name of an Authentik group exactly, press **Add**, choose its right, and **Save rights**.

**Check:** sign out. The sign-in page has a button **Sign in with Authentik**, and it works.

## Step 11. Draw the dependency map (optional)

**Where:** your browser, as an admin: **Administration, Components, Add a component**.

Start from the bottom, because a component must exist before another one can depend on it:

1. **Your network.** Enter its name, its type, its FQDN and its IP addresses.
2. **DNS, then Active Directory.** For both, tick **Everything depends on it**: you do not have to link them one by one.
3. **Then go up:** nodes, clusters, Prism Centrals, Nutanix Central, NDB, applications. For each one, tick what **It depends on**, and choose **Stops without it** or **Works with limits**.

The clusters and applications you entered in Network are already in the list. Edit them to complete them.

**A Nutanix cluster, its CVMs and its nodes**, in this order:

1. **The switches**, type `Switch`, each one depending on your network.
2. **The cluster**, type `AHV cluster`, with nothing else for now.
3. **Each node**, type `Node`. In **Part of**, choose the cluster. In **Network**, **Add a vswitch** for each one (`vs0`, `vs1`), with its bond and bond mode, and for each NIC the switch and the port, such as `Ethernet1/4`.
4. **Each CVM**, type `CVM`, part of the cluster, that depends on its node (**Stops without it**).
5. **Edit the cluster.** In **Redundancy**, **Add a group**, add its three CVMs, and choose **It needs at least 2**.

**Check:** open **Dependency map** and click your network. Everything that depends on it turns red. The nodes and CVMs of a cluster are one box: double-click it to see them. Click one switch: the nodes with a NIC on each switch are only **Limited**.

## Step 12. Teams, approvals and projects (optional)

**Where:** your browser, as an admin.

1. **Administration, Teams, Add a team.** Give it a name, add one or more groups of your directory, **Save team**. Everyone in those groups is in the team, and can sign in as a user even without `GG-Strongbox-Users`.
2. **In an account**, under **Who can see it**, choose **Some teams** and add the team. Others no longer see that account, even by searching.
3. **To protect a password**, tick **People must ask before they see the password**. Choose who answers (Admins or a team) and the longest time it may stay open.
4. **Projects**: admins press **New project**. Users press **Ask for a project**; the request appears in **Approvals** for every admin. A project has a name, why (100 characters), an objective (500 characters, several lines), a start and an estimated due date, and links and files from the start.
5. **Managers**: create the group `GG-Strongbox-Managers` in Active Directory and put the managers in it. In **Administration, Groups and rights**, give it the right **Manager**. A manager who is also an admin stays in `GG-Strongbox-Admins` too.
6. **Critical projects**: a manager opens a project, **Mark as critical**, and gives its due date. The owner then uses **Ask to change the due date**; another manager answers in **Approvals**.

**Check:** sign in as a user of the team. The account is there, with **Ask for access** instead of the password. Ask, answer as an admin in **Approvals**, and the password opens until the time chosen.

**Check the managers:** sign in as a manager, open a project: **Mark as critical** is there. As an admin who is not in `GG-Strongbox-Managers`, it is not.

## Step 13. Scan a subnet (optional)

When you create a subnet, **Scan it now** is ticked: Strongbox pings every address and tries the usual ports, then shows what answered. On any subnet, **Network**, open it, **Scan now**.

Ping works without root rights: `docker-compose.yml` sets `net.ipv4.ping_group_range` for the Strongbox container only. Nothing is needed on the server. On Kubernetes, the Helm chart sets the same setting, which Kubernetes counts as safe.

**Check:** the subnet page shows **Last scan**, and the addresses that answered are orange: **In use, found by scan**.

**Many subnets at once:** **Administration, Network, Import from CSV**. Columns `name, cidr, gateway, vlan, environments, clusters`, commas or semicolons; **Download the sample** shows one. Every line is checked, a line with an error is never imported, and nothing is saved until you press **Import**.

Deployment is finished. Go to Part 2.

---

# Part 2. Testing

## Test 1. Automated tests

**Where:** the server, in `/opt/strongbox`. It uses its own empty database: your Strongbox is not touched.

```bash
cd /opt/strongbox
sudo docker compose -f docker-compose.test.yml run --rm test
sudo docker compose -f docker-compose.test.yml down -v
```

**Expected:** `328 passed`. GitLab and GitHub also run these tests by themselves at each push, when a runner is available.

## Test 2. The installation

```bash
sudo bash scripts/check.sh
```

**Expected:** `Everything is fine.` It checks the key, the containers, HTTPS, the redirection, and that the database cannot be reached from the network.

## Test 3. What people see

You need two accounts: yours, in `GG-Strongbox-Admins`, and a test one in `GG-Strongbox-Users`. Use two browsers.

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

## Test 4. API forms

1. Admin: **API forms, New form**, then **Add these models**. For the real and complete Nutanix model, paste a link such as `https://developers.nutanix.com/api-reference?namespace=networking&version=v4.4`. The server needs Internet access for that.
2. Choose an action that is easy to undo, such as a VLAN in your lab. Save the form.
3. In **Environments**, add the address of your Prism Central.
4. Open the form, fill it in, and enter your Active Directory account.

**Expected:** `Accepted (202)` or `Created (201)`, and the new object appears in Prism Central, **created by you**. With `root` or `admin` instead of your account, Strongbox refuses.

## Test 5. Passwords, names and documents are really encrypted

1. Add an account named `svc-find-me` whose password is `Find-Me-123`.
2. Add a file to a project, and take an IP address.
3. Look for them, and for your own login, in the whole database:

```bash
sudo docker compose exec -T db pg_dump -U strongbox strongbox | grep -c -e 'Find-Me-123' -e 'svc-find-me' -e 'jeremie.moreau'
```

**Expected:** `0`.

## Test 6. A domain controller fails

1. Shut down `dc01`.
2. Sign in to Strongbox.

**Expected:** it works, a few seconds slower. **Administration, Directories** says that `dc01` does not answer. Start `dc01` again.

## Test 7. The backup works

A backup that was never restored is only a hope.

1. `sudo bash scripts/backup.sh`
2. In Strongbox, delete the account of test 5.
3. Restore the file that the first command named:
   ```bash
   sudo bash scripts/restore.sh backups/strongbox-2026-12-10-020000.dump
   ```
4. Sign in again.

**Expected:** the account is back, and its password is readable.

**When these seven tests are good, Strongbox is ready for real passwords.** Delete the test accounts first.

---

# Part 3. Updates

## Install a new version

Each version comes as two files: the complete folder (`.zip`), and the update (`.bundle`) for the folder you already have. Version 1.0c updates 1.0b.

**1. On your PC.** Leave the update in your Downloads folder. In the `strongbox` folder, these two lines put it in and send it to GitLab:

```bash
git pull --no-rebase --no-edit --tags "$HOME/Downloads/strongbox-1.0c-update.bundle" main
git push origin main v1.0c
```

**2. On the server,** make a backup, then install:

```bash
cd /opt/strongbox
sudo bash scripts/backup.sh
sudo git pull
sudo docker compose up -d --build
sudo bash scripts/check.sh
```

The tables of the database are upgraded automatically when Strongbox starts. What people entered is kept.

**Check:** `Everything is fine.` Wait 30 seconds and run the last line again if it is not.

## Go back to the old version

Use the backup made just before the update. What people changed since is lost.

```bash
cd /opt/strongbox
sudo git checkout v1.0b
sudo docker compose build
sudo bash scripts/restore.sh backups/FILE-MADE-BEFORE-THE-UPDATE.dump
sudo bash scripts/check.sh
```

Later, to follow the new versions again: `sudo git checkout main`.

If you forget the restore, nothing breaks: Strongbox refuses to start, and its log says that the database was upgraded by a newer version.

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

**1. Prepare the new server.** Use PostgreSQL 18, like the one that comes with Strongbox (13 or later works). On it, with `sudo -u postgres psql`:

```sql
CREATE ROLE strongbox LOGIN PASSWORD 'choose-a-long-password';
CREATE DATABASE strongbox OWNER strongbox ENCODING 'UTF8' TEMPLATE template0;
```

In its `pg_hba.conf`, allow the Strongbox server:

```
hostssl  strongbox  strongbox  192.168.1.60/32  scram-sha-256
```

In its `postgresql.conf`, check that `listen_addresses` lets it answer the network, and that `ssl = on` with a certificate. Open port 5432 in its firewall, and restart it. If that server runs Rocky Linux, first run `sudo restorecon -Rv /var/lib/pgsql`: without it, SELinux may stop PostgreSQL from reading a certificate you copied there.

**2. Make a backup:** `sudo bash scripts/backup.sh`

**3. Move.** In Strongbox: **Administration, Database**. Fill in the new server, press **Check this server**, then **Move everything**.

Choose **Encrypted, and its certificate is checked** if the certificate of PostgreSQL comes from your PKI. Otherwise, choose **without checking its certificate**.

**Check:** sign in again. **Administration, Database** shows the new address. Open one password.

**To go back:** press **Go back** on the same page. Changes made since the move are lost.

**4. A few days later, stop the old database:**

```bash
cd /opt/strongbox
sudo docker compose stop db
sudo sed -i 's/^COMPOSE_PROFILES=/#COMPOSE_PROFILES=/' .env
sudo docker compose up -d
sudo bash scripts/check.sh
```

Then press **Forget it** in **Administration, Database**.

> **`scripts/backup.sh` does not work any more from here.** Turn it off with `sudo systemctl disable --now strongbox-backup.timer`, and back up the new PostgreSQL server instead.

## Migration 2. To another Docker server

You need two things from the old server: the **master key** and a **backup**.

**1. On the old server:**

```bash
cd /opt/strongbox
sudo docker compose stop app
sudo bash scripts/backup.sh
```

**2. On the new server**, do [step 1](#step-1-prepare-the-server), 2.3 and [step 3](#step-3-copy-the-code-to-the-server). Then put the **old** key in place, before anything else:

```bash
sudo install -d -m 700 /etc/strongbox /opt/strongbox/backups
sudo sh -c 'cat > /etc/strongbox/master.key'     # paste the key of the old server, press Enter, then Ctrl+D
cd /opt/strongbox
sudo bash scripts/setup.sh strongbox.myhomelab.local
sudo docker compose up -d --build
```

The script must say `Master key:  kept`. Copy the backup file to `/opt/strongbox/backups/`, then:

```bash
sudo bash scripts/restore.sh backups/THE-FILE.dump
sudo bash scripts/check.sh
```

**3. Change the DNS name** `strongbox.myhomelab.local` to the new address.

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
sudo docker tag strongbox:local registry.myhomelab.local/jerem/strongbox:1.0c
sudo docker push registry.myhomelab.local/jerem/strongbox:1.0c
```

**1. Create the secrets.** `master.key` is the file of your Docker server, copied for a moment to the machine where `kubectl` runs.

```bash
kubectl create namespace strongbox
kubectl -n strongbox create secret generic strongbox-master-key --from-file=master.key
kubectl -n strongbox create secret tls strongbox-tls --cert=strongbox-full-chain.crt --key=strongbox.key
```

Then one of these two lines:

```bash
# Way A
kubectl -n strongbox create secret generic strongbox-database --from-literal=url='postgresql://strongbox:PASSWORD@pg01.myhomelab.local:5432/strongbox?sslmode=require'
# Way B (letters and digits only)
kubectl -n strongbox create secret generic strongbox-database --from-literal=password='LettersAndDigits'
```

**2. Write your settings** in `my-values.yaml`:

```yaml
image:
  repository: registry.myhomelab.local/jerem/strongbox
host: strongbox.myhomelab.local
database:
  external: true        # false for way B
ingress:
  className: traefik    # or nginx
```

**3. Stop Strongbox on Docker**, so that two copies never work at the same time:

```bash
sudo docker compose stop app
```

Way B only: also run `sudo bash scripts/backup.sh`, and copy the file it names to the machine where `kubectl` runs.

**4. Install:**

```bash
helm upgrade --install strongbox helm/strongbox -n strongbox -f my-values.yaml
kubectl -n strongbox rollout status deployment/strongbox
```

**5. Way B only: put the data in.**

```bash
kubectl -n strongbox scale deployment/strongbox --replicas=0
kubectl -n strongbox exec strongbox-db-0 -- dropdb -U strongbox --if-exists --force strongbox
kubectl -n strongbox exec strongbox-db-0 -- createdb -U strongbox strongbox
kubectl -n strongbox exec -i strongbox-db-0 -- pg_restore -U strongbox -d strongbox --no-owner --exit-on-error < THE-FILE.dump
kubectl -n strongbox scale deployment/strongbox --replicas=1
```

**6. Change the DNS name** `strongbox.myhomelab.local` to the address of the ingress.

**Check:** `kubectl -n strongbox get pods` shows everything `Running` and `1/1`. Sign in, and open one password. Then delete the copies of `master.key` and of the certificate key that you made for step 1.

**To go back, way A:** `helm uninstall strongbox -n strongbox`, change the DNS name back, then `sudo docker compose up -d` on the Docker server.

## Migration 4. Change the master key

Do it if someone who knew the key leaves. Strongbox is closed for about a minute.

```bash
cd /opt/strongbox
sudo bash scripts/backup.sh
sudo docker compose stop app
sudo bash -c 'umask 077; head -c 32 /dev/urandom | base64 > /etc/strongbox/new.key; chown 10001:10001 /etc/strongbox/new.key; chmod 400 /etc/strongbox/new.key'
sudo docker compose run --rm -v /etc/strongbox/new.key:/run/secrets/new.key:ro,z app change-master-key /run/secrets/new.key
```

It must say how many secrets were encrypted again. Only then:

```bash
sudo mv /etc/strongbox/master.key /etc/strongbox/old.key
sudo mv /etc/strongbox/new.key /etc/strongbox/master.key
sudo docker compose up -d --force-recreate app
```

**Check:** sign in, and open one password. Save the new key as in step 4. Backups made **before** the change still need the old key: keep both until those backups are gone.

---

# Option B. The image comes from a registry

Instead of building on the server, GitLab or GitHub builds the image at each push. Use it when several servers, or Kubernetes, need the same image.

| | Local GitLab | GitHub |
|---|---|---|
| File used | `.gitlab-ci.yml` | `.github/workflows/ci.yml` |
| Needs | The container registry turned on, and a runner of type `docker` with `privileged = true` | Nothing |
| Image | `registry.myhomelab.local/jerem/strongbox:1.0c` | `ghcr.io/your-name/strongbox:1.0c` |
| Password for the server | Settings, Repository, Deploy tokens, with `read_registry` | A personal token with `read:packages` |

1. Push the tag `v1.0c`. The pipeline tests the code, then makes the image `1.0c`.
2. On the server, if the registry's certificate comes from your PKI:
   ```bash
   sudo mkdir -p /etc/docker/certs.d/registry.myhomelab.local
   sudo cp my-root-ca.crt /etc/docker/certs.d/registry.myhomelab.local/ca.crt
   ```
3. Do steps 1 to 4 of Part 1. In `/opt/strongbox/.env`, remove the `#` in front of `STRONGBOX_IMAGE`, and write the address of the image.
4. Instead of step 5:
   ```bash
   sudo docker login registry.myhomelab.local
   cd /opt/strongbox
   sudo docker compose pull app
   sudo docker compose up -d --no-build
   ```

For an update, change the version in `.env` and run the last three lines again.

---

# Help

First look here:

```bash
cd /opt/strongbox
sudo bash scripts/check.sh
sudo docker compose logs --tail 50 app
```

| Problem | Cause and solution |
|---|---|
| `no configuration file provided: not found` | You are in another folder. Run `cd /opt/strongbox` first |
| Docker does not start | Do the [repair](#docker-does-not-start) below |
| `git clone` on the server asks for a password | The server has no key, or GitLab does not know it. Do step 2.3 |
| `git clone` on the server says that the project could not be found | Its address is wrong: do step 3.1. Or the key of step 2.3 is not in this project |
| `git push` is refused | See the table in step 2.2 |
| `Permission denied`, and `sudo ausearch -m avc -ts recent` shows something | SELinux blocked it. Do not turn SELinux off. Files you moved from another place: `sudo restorecon -Rv /opt/strongbox`. A folder of the server used by a container: add `:z` after its name |
| `The master key does not match this database` | The key was replaced. Put back the one saved in step 4 |
| `The master key file ... exists but Strongbox may not read it` | Run `sudo bash scripts/setup.sh`: it corrects the rights |
| `This database was upgraded by a newer version` | See [Go back to the old version](#go-back-to-the-old-version) |
| Test connection: `its name is unknown to the DNS` | The server does not use your DNS. Check with `getent hosts dc01.myhomelab.local` |
| Test connection: `its certificate is not signed by a trusted CA` | Publish the Root CA **and** the Sub CA, as in step 6.3 |
| Test connection: `its certificate is for another name` | Use the full name of the domain controller, not its IP address |
| Test connection: `it does not answer` | Port 636 is closed, or the domain controller has no certificate. Check with `openssl s_client -connect dc01.myhomelab.local:636` |
| `Your account is not in a group that may use this application` | Add the person to a group, then they sign in again |
| Someone changed group, but their rights did not change | Groups are read at sign-in. They sign out and in again |
| No one can sign in any more | Use the emergency account. If its password is lost, do step 6.1 again |
| `Too many wrong passwords` | Wait 15 minutes. For the emergency account, step 6.1 removes the pause |
| `port is already allocated` at start | Something else uses port 80 or 443. Change `HTTP_PORT` and `HTTPS_PORT` in `.env`, then `sudo docker compose up -d` |
| `git pull` says that local files would be overwritten | Someone changed a file in `/opt/strongbox`. `sudo git stash`, then try again |
| The build cannot download Python packages | The server has no Internet access. In `.env`, use your own mirror: `PIP_INDEX_URL`, `BASE_IMAGE`, `POSTGRES_IMAGE` |
| `denied` when pulling the image, option B | `sudo docker login` again, with a token that can read the registry |
| `Someone must agree before you see this password` | The account needs approval. Press **Ask for access**, then wait for an answer in **Approvals** |
| A user does not see an account | It is for **Some teams**, and the user is in none of them. Groups are read at sign-in: they sign out and in again |
| `Ping is not allowed on this server` after a scan | The container was started without the setting of step 13. Run `sudo docker compose up -d --force-recreate app`. Ports were still tried |
| `Scans are limited to a /22` | Split the subnet in smaller ones, or scan it from the parts you use |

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

## Where things are

| What | Where | In the backup? |
|---|---|---|
| Master key | `/etc/strongbox/master.key` | **No. Save it yourself** |
| Settings of the server | `/opt/strongbox/.env` | No |
| Everything people enter | Docker volume `strongbox_db18` (PostgreSQL 18) | Yes |
| Address of the database after migration 1 | Docker volume `strongbox_data`, encrypted | No |
| Nightly backups | `/opt/strongbox/backups` | |

## Commands

| To | Command, in `/opt/strongbox` |
|---|---|
| Stop, start | `sudo docker compose stop`, `sudo docker compose up -d` |
| See what happens | `sudo docker compose logs -f app` |
| New emergency password | `sudo docker compose exec app python -m strongbox set-emergency-password` |
| Turn the emergency account off | `sudo docker compose exec app python -m strongbox set-emergency-password --off` |
| Every other command | `sudo docker compose exec app python -m strongbox --help` |

> **Never run `docker compose down -v`.** The `-v` deletes the database.
