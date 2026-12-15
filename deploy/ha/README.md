# Two app servers on one highly available PostgreSQL (2.0, design 4)

Examples for DEPLOYMENT.md, Part 5, design 4. Copy them to the two load balancer VMs and change the addresses.

| File | Where | What it does |
|---|---|---|
| `haproxy.cfg` | `/etc/haproxy/haproxy.cfg` on lb01 and lb02 | Sends HTTPS (TCP, the certificate stays on IT Factory) and HTTP to both app servers; a server that fails `/health` gets no traffic |
| `keepalived.conf` | `/etc/keepalived/keepalived.conf` on lb01 and lb02 | Keeps the VIP of `it-factory.emeagso2026.local` on the load balancer whose HAProxy runs |

The database is your PostgreSQL with Patroni (such as the NDB PostgreSQL 18 golden image: etcd, Patroni, HAProxy and
Keepalived), reached through its own HAProxy on the port that always leads to the primary (5000 in that image).
