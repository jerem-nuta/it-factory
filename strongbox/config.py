"""Settings read from the environment. Everything else is kept in the database."""

import os


def _flag(name: str, default: bool) -> bool:
    value = os.environ.get(name, "").strip().lower()
    return default if not value else value in ("1", "on", "yes", "true")


# Name people type in their browser.
HOST = os.environ.get("STRONGBOX_HOST", "localhost").strip().lower()

# First database. After a move, the address kept in DATA_DIR/database.json is used instead.
DATABASE_URL = os.environ.get("STRONGBOX_DATABASE_URL", "").strip()

# The only secret that is never in the database.
KEY_FILE = os.environ.get("STRONGBOX_KEY_FILE", "/run/secrets/master.key")

DATA_DIR = os.environ.get("STRONGBOX_DATA", "/data")

# Off when something in front of Strongbox handles HTTPS, such as a Kubernetes ingress.
TLS = _flag("STRONGBOX_TLS", True)

# Ports inside the container.
LISTEN_HTTP = int(os.environ.get("STRONGBOX_LISTEN_HTTP", "8080"))
LISTEN_HTTPS = int(os.environ.get("STRONGBOX_LISTEN_HTTPS", "8443"))

# Ports on the server, as written in the .env file.
HTTP_PORT = os.environ.get("HTTP_PORT", "80").strip() or "80"
HTTPS_PORT = os.environ.get("HTTPS_PORT", "443").strip() or "443"

# "docker", "kubernetes" or "other": only changes the help shown in the settings pages.
BUILTIN_DB = os.environ.get("STRONGBOX_BUILTIN_DB", "db").strip()  # name of the database that comes with Strongbox
PLATFORM = os.environ.get("STRONGBOX_PLATFORM", "other").strip().lower()

SESSION_IDLE_MINUTES = int(os.environ.get("STRONGBOX_SESSION_IDLE_MINUTES", "30"))
SESSION_MAX_HOURS = int(os.environ.get("STRONGBOX_SESSION_MAX_HOURS", "10"))

COOKIE = "strongbox_session"
DEFAULT_NAME = "Strongbox"
ENVIRONMENTS = ["Production", "Staging", "Lab"]
