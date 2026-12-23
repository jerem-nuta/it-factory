"""2.7c: a stand-in HYCU controller. Its fields are those of HYCU's page "Common REST API parameters" and of public monitoring plugins.

Nothing here comes from a real HYCU: what it cannot show is which fields another version has, and how it words its errors.
"""

import base64
import datetime as dt
import re
from urllib.parse import unquote

URL, API_KEY = "https://hycu.lab.test:8443", "hycu-key-of-the-stand-in"
GIB = 1 << 30


def ms(t: dt.datetime) -> int:
    """A date as HYCU gives it."""
    return int(t.timestamp() * 1000)


class Hycu:
    """One controller: its VMs, jobs, targets and policies."""

    def __init__(self):
        self.calls, self.encoded, self.vms, self.jobs, self.targets, self.policies, self.points = [], False, [], [], [], [], []
        self.licence, self.refuse, self.old = None, set(), False  # old: a version that takes neither the order nor the filter of the jobs

    def install(self, monkeypatch) -> "Hycu":
        """Take the place of the network."""
        from itfactory import hycu, web
        monkeypatch.setattr(hycu, "fetch", self.fetch)
        monkeypatch.setattr(web, "check_target", lambda url: None)
        return self

    def fetch(self, c, base, path, head):
        """hycu.fetch: one GET."""
        assert base == URL
        self.calls.append(path)
        key = base64.b64encode(API_KEY.encode()).decode() if self.encoded else API_KEY
        if head["Authorization"] not in (f"Bearer {key}", "Basic " + base64.b64encode(b"reader:Hycu-Passw0rd").decode()):
            return 401, {"message": {"type": "ERROR"}}
        what, _, query = path.partition("?")
        q = [x.split("=", 1) for x in query.split("&") if "=" in x]
        if what in self.refuse:
            return 500, {"message": {"type": "ERROR", "detailsDescriptionEn": "It broke"}}
        rows = {"vms": self.vms, "jobs": self.jobs, "targets": self.targets, "policies": self.policies, "vms/backups": self.points, "administration/controller": [{"softwareVersion": "5.1.1"}],
                "administration/license": [self.licence] if self.licence else []}.get(what)
        if rows is None and (m := re.fullmatch(r"vms/([^/]+)/backups", what)):
            rows = [x for x in self.points if x["vmUuid"] == m[1]]
        if rows is None:
            return 404, {"message": {"type": "ERROR"}}
        every = len(rows)
        for k, v in q:
            if k == "filter":
                if self.old:
                    return 400, {"message": {"type": "ERROR"}}
                m = re.fullmatch(r"(\w+)#AFR#(\d+)", unquote(v))
                assert m, v
                rows = [x for x in rows if x.get(m[1], 0) >= int(m[2])]
            elif k == "orderBy":
                rows = sorted(rows, key=lambda x: x.get(v.lstrip("-"), 0), reverse=v.startswith("-"))
        size, n = int(dict(q)["pageSize"]), int(dict(q)["pageNumber"])
        assert size <= 10000 and n >= 1
        return 200, {"metadata": {"totalEntityCount": len(rows), "grandTotalEntityCount": every}, "entities": rows[(n - 1) * size:n * size], "message": {"type": "OK"}}

    # ---------- what it has

    def vm(self, name: str, ext: str = "", policy: str = "", comp: str = "GREEN") -> dict:
        """A VM it knows."""
        x = {"uuid": f"h-{name}", "vmName": name, "externalId": ext, "status": "PROTECTED" if policy else "UNPROTECTED", "protectionGroupName": policy or None, "compliancyStatus": comp if policy else "GREY",
             "numCoresPerCpu": 2, "diskCapacityInBytes": 100 * GIB}
        self.vms.append(x)
        return x

    def point(self, name: str, at: dt.datetime, status: str = "OK") -> None:
        """A backup of a VM."""
        self.points.append({"uuid": f"p{len(self.points)}", "vmUuid": f"h-{name}", "vmName": name, "status": status, "type": "BACKUP", "common": {"modified": ms(at)}})

    def job(self, title: str, at: dt.datetime, status: str = "OK", **more) -> dict:
        """A job."""
        x = {"uuid": f"j{len(self.jobs) + 1}", "taskName": title, "status": status, "type": "BACKUP", "startTime": ms(at), "createdTime": ms(at), **more}
        self.jobs.append(x)
        return x

    def target(self, name: str, size: int, free: int, **more) -> dict:
        """Where backups go; sizes in GiB."""
        x = {"uuid": f"t-{name}", "name": name, "type": "NFS", "status": "ACTIVE", "health": "GREEN", "totalSizeInBytes": size * GIB, "freeSizeInBytes": free * GIB, "testResult": "OK", **more}
        self.targets.append(x)
        return x
