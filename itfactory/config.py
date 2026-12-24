"""Settings read from the environment. Everything else is kept in the database."""

import os


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name, "").strip().lower()
    return default if not value else value in ("1", "on", "yes", "true")


# Name people type in their browser.
HOST = os.environ.get("ITFACTORY_HOST", "localhost").strip().lower()

# First database. After a move, the address kept in DATA_DIR/database.json is used instead.
DATABASE_URL = os.environ.get("ITFACTORY_DATABASE_URL", "").strip()

# The only secret that is never in the database.
KEY_FILE = os.environ.get("ITFACTORY_KEY_FILE", "/run/secrets/master.key")
VAULT_KEY_FILE = os.environ.get("ITFACTORY_VAULT_KEY_FILE", "/run/secrets/vault/vault.key")  # 2.4b: the vault key, full servers only
READONLY = os.environ.get("ITFACTORY_READONLY", "") == "1"  # 2.4b: a read-only server: no key on its disk, every change refused
KEEPER_SOCKET = os.environ.get("ITFACTORY_KEEPER_SOCKET", "/run/keeper/keeper.sock")  # 2.4b: the keeper of a read-only server
READONLY_NAME = os.environ.get("ITFACTORY_READONLY_NAME", "").strip()  # 2.4b: its name, as added on the primary
PRIMARY_URL = os.environ.get("ITFACTORY_PRIMARY_URL", "").strip()  # 2.4b: where it asks for its keys
PRIMARY_CA = os.environ.get("ITFACTORY_PRIMARY_CA", "/etc/it-factory/readonly/primary-ca.pem")  # 2.4b: the CA that signed the primary
READONLY_IDENTITY = os.environ.get("ITFACTORY_READONLY_IDENTITY", "/etc/it-factory/readonly/identity.pem")  # 2.4b: signs its asks; no key
LOCAL_DATABASE_URL = os.environ.get("ITFACTORY_LOCAL_DATABASE_URL", "").strip()  # 2.4b: sign-ins and Activity of a read-only server
READONLY_TLS_CERT = os.environ.get("ITFACTORY_READONLY_TLS_CERT", "/etc/it-factory/readonly/tls.crt")  # 2.4b: its own name, its own certificate
READONLY_TLS_KEY = os.environ.get("ITFACTORY_READONLY_TLS_KEY", "/etc/it-factory/readonly/tls.key")

DATA_DIR = os.environ.get("ITFACTORY_DATA", "/data")
# 2.6g: the files of the Software library. In Docker, the volume "library", or the folder LIBRARY_DIR of .env (a disk of its own).
LIBRARY_DIR = os.environ.get("ITFACTORY_LIBRARY", "/library")
# 2.7e (Jerem, 24 December 2026, 12:06: "library is sync between all the instances of it-factory ?"): with several servers, one folder that every
# server mounts at the same place (NFS, or a share of Nutanix Files). LIBRARY_SHARED=yes in .env, on every server, says that it is so.
LIBRARY_SHARED = os.environ.get("ITFACTORY_LIBRARY_SHARED", "").strip().lower() in ("1", "yes", "true", "on")
# 2.7b: the container registry (scripts/setup-registry.sh): the files IT Factory writes for it, and its images (read here only to say the room left).
REGISTRY_CONF = os.environ.get("ITFACTORY_REGISTRY_CONF", "/run/registry")
REGISTRY_DIR = os.environ.get("ITFACTORY_REGISTRY", "/registry")
REGISTRY_PORT = os.environ.get("ITFACTORY_REGISTRY_PORT", "5443").strip() or "5443"
# Shared with the updater service of the server (scripts/install-updater.sh). Without it, Administration, Updates says so.
UPDATES_DIR = os.environ.get("ITFACTORY_UPDATES", "/updates")
SECRETS_DIR = os.environ.get("ITFACTORY_SECRETS", "/run/it-factory-ha")  # 2.3b: one-shot secrets for the updater (tmpfs)

# Off when something in front of IT Factory handles HTTPS, such as a Kubernetes ingress.
TLS = _flag("ITFACTORY_TLS", True)

# Ports inside the container.
LISTEN_HTTP = int(os.environ.get("ITFACTORY_LISTEN_HTTP", "8080"))
LISTEN_HTTPS = int(os.environ.get("ITFACTORY_LISTEN_HTTPS", "8443"))

# Ports on the server, as written in the .env file.
HTTP_PORT = os.environ.get("HTTP_PORT", "80").strip() or "80"
HTTPS_PORT = os.environ.get("HTTPS_PORT", "443").strip() or "443"

# "docker", "kubernetes" or "other": only changes the help shown in the settings pages.
BUILTIN_DB = os.environ.get("ITFACTORY_BUILTIN_DB", "db").strip()  # name of the database that comes with IT Factory
PLATFORM = os.environ.get("ITFACTORY_PLATFORM", "other").strip().lower()

# Defaults of Administration, General settings, Sign-in. 15 minutes and 30 minutes are what PCI DSS asks.
SESSION_IDLE_MINUTES = int(os.environ.get("ITFACTORY_SESSION_IDLE_MINUTES", "15"))
PAUSE_MINUTES = int(os.environ.get("ITFACTORY_PAUSE_MINUTES", "30"))
PAGES_AT_ONCE = max(1, int(os.environ.get("ITFACTORY_PAGES_AT_ONCE", "4")))  # 2.6a: pages made at the same time by one process (app.py)
SESSION_MAX_HOURS = int(os.environ.get("ITFACTORY_SESSION_MAX_HOURS", "10"))

COOKIE = "itfactory_session"
DEFAULT_NAME = "IT Factory"
ENVIRONMENTS = ["Production", "Staging", "Lab"]
