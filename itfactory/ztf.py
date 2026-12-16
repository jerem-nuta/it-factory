"""Cluster deployment with ZTF (2.2): IT Factory hands jobs to the container it-factory-ztf.

The container runs ZTF 2.x and a small job server (addons/ztf/jobs.py). It is only on the internal network
"addons" with IT Factory, and on the network that reaches Foundation Central, Prism Central and the nodes. It never
gets the Docker socket. Each call carries the token of /run/secrets/addons/ztf.token. Passwords are sent with the
job, for that run only: input.yml names them as {var.name}, and the job server masks them in the log.
"""

import json
import os
import urllib.error
import urllib.request

URL = os.environ.get("ITFACTORY_ZTF_URL", "http://ztf:8790")
TOKEN_FILE = os.environ.get("ITFACTORY_ZTF_TOKEN", "/run/secrets/addons/ztf.token")
ACTIONS = ("plan", "refresh", "apply", "destroy")
_open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open  # never through a proxy: the container is next door


class ZtfError(Exception):
    """The ZTF container cannot be reached, or refused the job (its reason is the message)."""


def _token() -> str:
    try:
        with open(TOKEN_FILE, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        raise ZtfError("ZTF is not set up on this server: run scripts/setup-ztf.sh.") from None


def _call(method: str, path: str, body: dict | None = None, timeout: float = 15, auth: bool = True) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, method=method)  # noqa: S310  URL is fixed by the server's settings, http only on the internal network
    req.add_header("Content-Type", "application/json")
    if auth:
        req.add_header("Authorization", "Bearer " + _token())
    try:
        with _open(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read() or b"{}").get("error", "")
        except ValueError:
            why = ""
        raise ZtfError(why or f"The ZTF container answered {e.code}.") from None
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise ZtfError(f"The ZTF container does not answer ({getattr(e, 'reason', e)}). Is the profile ztf on?") from None


def health() -> dict:
    """{"ok", "ztf": version, "running": jobs}, without the token: used by Check before running."""
    return _call("GET", "/health", auth=False, timeout=5)


def submit(cluster: str, action: str, input_yml: str, global_yml: str = "", secrets: dict[str, str] | None = None) -> dict:
    """Start one ZTF command for one cluster. One job at a time per cluster."""
    if action not in ACTIONS:
        raise ZtfError("The action is plan, refresh, apply or destroy.")
    return _call("POST", "/jobs", {"cluster": cluster, "action": action, "input": input_yml, "global": global_yml, "secrets": secrets or {}})


def job(job_id: str) -> dict:
    """The state of one job: queued, running, ok, failed or stopped, and its return code."""
    return _call("GET", f"/jobs/{job_id}")


def log(job_id: str, start: int = 0) -> dict:
    """{"lines": up to 2,000 lines from start, passwords masked, "next", "state"}."""
    return _call("GET", f"/jobs/{job_id}/log?from={int(start)}")


def stop(job_id: str) -> dict:
    """Stop a running job (ztf is told to stop; what it already did stays done)."""
    return _call("POST", f"/jobs/{job_id}/stop", {})


def forget(cluster: str) -> dict:
    """Remove the ZTF state of a cluster, at the end of its booking: the next deployment starts from nothing."""
    return _call("POST", f"/state/{cluster}/forget", {})
