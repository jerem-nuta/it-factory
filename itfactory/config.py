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

DATA_DIR = os.environ.get("ITFACTORY_DATA", "/data")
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
SESSION_MAX_HOURS = int(os.environ.get("ITFACTORY_SESSION_MAX_HOURS", "10"))

COOKIE = "itfactory_session"
DEFAULT_NAME = "IT Factory"
ENVIRONMENTS = ["Production", "Staging", "Lab"]
