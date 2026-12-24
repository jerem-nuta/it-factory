# IT Factory: the machines for nkp

From version 2.7d. Every name and address here is a sample: `lab.example`, `nkp-tools-01`, `192.0.2.60`, `pc-a`.

A machine for nkp is a Linux VM where IT Factory runs the program `nkp`. Before 2.7d, `nkp` ran on the server of IT Factory, which holds the vault. Now the trials, the first cluster and the load of an NKP version run on a VM of their own.

Until one machine is ready, `nkp` still runs on the server, as in 2.7c. Nothing breaks when you update.

## 1. What you need

| | |
|---|---|
| System | Rocky Linux 9 or 10, RHEL 9, or Ubuntu 22.04 or 24.04. Python 3.8 or later is on all of them |
| Size | 4 vCPU, 16 GB of memory, one disk of 128 GB |
| Container tool | Docker or Podman. If there is none, IT Factory installs Podman from the repositories of the machine |
| A user | One that signs in over SSH and may use sudo, such as `sysadmin`. It is used once, to set the machine up |
| How many | One is enough to start. Add one for each site, or more to make several clusters side by side |

The small cluster that `nkp` starts to make a first cluster needs 8 GB of free memory and 20 GB of free disk for about one hour. One NKP version with its images takes up to 100 GB while it is loaded.

## 2. What must be open on the network

| From | To | Port | Why |
|---|---|---|---|
| IT Factory (each server) | The machine | 22 | IT Factory signs in there |
| The machine | Prism Central | 9440 | `nkp` makes the nodes |
| The machine | IT Factory | 443 | It reads the NKP bundle from the Software library |
| The machine | The registry | 5443 | It sends the images, and the small cluster takes its own |
| The machine | The network of the nodes | 6443 | It follows the new cluster until it manages itself |

Nothing else. The machine needs no internet.

## 3. Make the VM

The sample file is `deploy/cloud-init/nkp-machine.yaml`. It makes the user `sysadmin` with your SSH key, grows the disk, sets the clock and installs Podman.

1. Copy the file and change three things: the name (`hostname` and `fqdn`), and the public key under `ssh_authorized_keys`.
2. In Prism Central, create a VM: 4 vCPU, 16 GB, the Rocky Linux GenericCloud image as its disk, grown to 128 GB, one network card.
3. In **Guest Customization**, choose **Cloud-init (Linux)**, **Custom Script**, and paste the file. The first line must stay `#cloud-config`.
4. Give the VM a fixed address in Prism Central, and start it.
5. On the console of the VM, read its SSH fingerprint. You will compare it in IT Factory:

```
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

A VM you already have works too, if it fits part 1.

## 4. Add it in IT Factory

In **Administration, Applications, Kubernetes**, the card **The machines for nkp**, press **Add a machine**.

1. Type its name, its address and the user. Type the password of this user, or paste its private key. A VM made with the cloud-init file takes the key only.
2. Tick the Prism Centrals it works for. With none ticked, it works for all of them.
3. Press **Read its SSH key**. Compare the fingerprint with the one of part 3, then tick **The fingerprint is the same**. Nothing is sent to the machine before that.
4. Press **Look at it**. IT Factory reads what the machine has and what it reaches. Nothing is changed. Correct what is in red, then look again.
5. Read **What will be done there**, then press **Set it up**. It takes about 5 minutes.

The password or the private key you typed is used for this set-up only. It is never saved and never written in a log.

## 5. What IT Factory puts on the machine

| What | Where | Why |
|---|---|---|
| A user, `itfactory-nkp` | Its SSH key is good from the addresses of IT Factory only | IT Factory signs in with it from then on |
| One program, `box.py` | `/var/lib/it-factory-nkp` | The only thing this user may run with sudo |
| One sudo rule | `/etc/sudoers.d/it-factory-nkp` | For `box.py` alone |
| The CA of IT Factory | `/var/lib/it-factory-nkp/ca.pem` | To check the library and the registry over HTTPS |
| `nkp`, `kubectl` and the image of the small cluster | `/var/lib/it-factory-nkp/programs/2.19.0` | Copied from the Software library, each compared by its SHA-256 |

The private key of `itfactory-nkp` is made by IT Factory and kept encrypted in its database. No page shows it.

No password stays on the machine. Each job brings the passwords it needs, keeps them in memory, and its files are removed at its end.

## 6. Day to day

- **One job at a time.** A machine that works shows **Busy**, with the job. Another job waits, or you choose another machine in the form.
- **Which machine.** IT Factory takes one that works for the Prism Central of the job and is free. Among several, the one with the most room.
- **The line is cut.** A first cluster goes on there. IT Factory reads where it is when the machine answers again.
- **Another NKP version.** Open the machine, **Add a version of the library**. A version is also copied by itself the first time a job needs it.
- **Several servers of IT Factory.** Type their addresses in **Other servers of IT Factory** when you add the machine, so each one may sign in there.

Buttons of a machine:

| Button | What it does |
|---|---|
| **Look again** | Reads what the machine has now |
| **Stop its job** | Shown while a job runs. Ends a job that hangs: its change then says that it stopped. What it made in Prism Central stays |
| **Clean it** | Removes what a stopped install left there. Nothing is touched in Prism Central |
| **Take it away** | Removes the files and the sudo rule of IT Factory there, and the machine from the list. The clusters it made are not touched |

## 7. When something goes wrong

| What you see | What to do |
|---|---|
| **The SSH key of the machine is not the one that was accepted** | The VM was made again, or another machine answers at this address. Check on its console, take the machine away and add it again |
| **It does not reach Prism Central**, IT Factory or the registry | Open the port of part 2 between the two subnets, then **Look again** |
| **Does not answer** | The VM is stopped, or port 22 is closed from IT Factory. A job that runs there goes on |
| **Its clock is not right** | `sudo systemctl enable --now chronyd` on the machine. Certificates are refused when the clock is wrong |
| **No Docker and no Podman**, and the set-up stops | The repositories of the machine have no Podman. Point them to your mirror, install it, then set the machine up again |
| **A small cluster is left there** | An install stopped. Press **Clean it** |
| The machine stays **Busy** and the lines of the change do not move | **Stop its job**, then **Clean it**, and send the change again |
| The first cluster stopped | Its page shows the last lines of `nkp`, and **Clean it**. The VMs it made stay in Prism Central: find them there by the name of the cluster |

To see what a job did, on the machine:

```
sudo ls -l /var/lib/it-factory-nkp/jobs
```

Each job has a `.log` file there. Passwords are never written in it.

## 8. Take IT Factory away by hand

If the machine no longer answers to IT Factory and you want it clean:

```
sudo rm -f /etc/sudoers.d/it-factory-nkp
sudo rm -rf /var/lib/it-factory-nkp
sudo userdel -r itfactory-nkp
```

## 9. What is not there yet

- The upgrade of the management cluster from a machine.
- A node image built on a machine with `nkp create image`.

This guide was checked on a stand-in machine. The first real machine of your lab is the first real test: tell what differs.
