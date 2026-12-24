"""A small S3 client for the encrypted exports of 2.0: put, list, get and delete objects in one bucket.

Signature Version 4 with path-style addresses (https://objects.lab/bucket/key), as Nutanix Objects, MinIO, Ceph and
AWS all accept. HTTPS only, the published certificate authorities only, never an address only this server can reach:
the same rules as every other call of IT Factory. No outside library: the signing is the documented algorithm.
"""

import datetime as dt
import hashlib
import hmac
import re
import xml.etree.ElementTree as ET  # noqa: S405  answers of the bucket the admin chose, over HTTPS; no entities are resolved
from urllib.parse import quote, unquote, urlsplit

import httpx

from . import web
from .net import Refused

EMPTY = hashlib.sha256(b"").hexdigest()
TIMEOUT = 120
NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
BUCKET = re.compile(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")


def _hmac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode(), hashlib.sha256).digest()


def sign(method: str, url: str, headers: dict, payload_hash: str, access: str, secret: str, region: str, when: dt.datetime, service: str = "s3") -> dict:
    """The headers of a request signed with AWS Signature Version 4. `headers` are the ones to sign besides host and x-amz-*."""
    p = urlsplit(url)
    amz = when.strftime("%Y%m%dT%H%M%SZ")
    day = amz[:8]
    all_ = {k.lower(): str(v).strip() for k, v in headers.items()}
    all_ |= {"host": p.netloc, "x-amz-date": amz, "x-amz-content-sha256": payload_hash}
    names = sorted(all_)
    pairs = sorted((quote(unquote(a.partition("=")[0]), safe="-_.~"), quote(unquote(a.partition("=")[2]), safe="-_.~")) for a in p.query.split("&") if a)
    query = "&".join(f"{k}={v}" for k, v in pairs)
    request = "\n".join([method, quote(p.path or "/", safe="/-_.~%"), query, "".join(f"{k}:{all_[k]}\n" for k in names), ";".join(names), payload_hash])
    scope = f"{day}/{region}/{service}/aws4_request"
    text = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(request.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret).encode(), day), region), service), "aws4_request")
    signature = hmac.new(key, text.encode(), hashlib.sha256).hexdigest()
    out = {k: v for k, v in all_.items() if k != "host"}
    out["authorization"] = f"AWS4-HMAC-SHA256 Credential={access}/{scope}, SignedHeaders={';'.join(names)}, Signature={signature}"
    return out


class Bucket:
    """One bucket on one S3 endpoint."""

    def __init__(self, endpoint: str, bucket: str, access: str, secret: str, region: str = "us-east-1", cas: str = ""):
        p = urlsplit(endpoint.strip().rstrip("/"))
        if p.scheme != "https" or not p.hostname or p.path or p.query:
            raise Refused("Give the address of the S3 endpoint with https and no path, such as https://objects.emeagso2026.local.")
        if not BUCKET.match(bucket):
            raise Refused("A bucket name has 3 to 63 small letters, digits, dots and dashes.")
        if not access or not secret:
            raise Refused("Give the access key and the secret key.")
        self.base, self.bucket, self.access, self.secret, self.region, self.cas = f"https://{p.netloc}", bucket, access, secret, region or "us-east-1", cas

    def _url(self, key: str = "", query: str = "") -> str:
        return f"{self.base}/{self.bucket}" + ("/" + quote(key, safe="/-_.~") if key else "/" if not query else "") + (f"?{query}" if query else "")

    def _call(self, method: str, url: str, body: bytes = b"", extra: dict | None = None) -> httpx.Response:
        web.check_target(url)
        h = sign(method, url, extra or {}, hashlib.sha256(body).hexdigest() if body else EMPTY, self.access, self.secret, self.region, dt.datetime.now(dt.timezone.utc))
        try:
            with web.client(self.cas, timeout=TIMEOUT) as c:
                r = c.request(method, url, headers=h, content=body or None)
        except httpx.HTTPError as e:
            raise Refused(f"{urlsplit(url).netloc} cannot be reached. {web.why(e)}") from None
        if r.status_code >= 300 and not (method == "DELETE" and r.status_code == 404):
            raise Refused(_why(r))
        return r

    def policy(self) -> dict | None:
        """2.7e: the policy of the bucket (GetBucketPolicy), None when it has none: then only its owner opens it. Reading only."""
        url = self._url(query="policy")
        web.check_target(url)
        h = sign("GET", url, {}, EMPTY, self.access, self.secret, self.region, dt.datetime.now(dt.timezone.utc))
        try:
            with web.client(self.cas, timeout=15) as c:
                r = c.request("GET", url, headers=h)
        except httpx.HTTPError as e:
            raise Refused(f"{urlsplit(url).netloc} cannot be reached. {web.why(e)}") from None
        if r.status_code == 404 and b"NoSuchBucketPolicy" in r.content:
            return None
        if r.status_code >= 300:
            raise Refused(_why(r))
        try:
            doc = r.json()
        except ValueError:
            raise Refused("The policy of the bucket cannot be read: is this an S3 endpoint?") from None
        return doc if isinstance(doc, dict) else None

    def put(self, key: str, data: bytes) -> None:
        """Upload one object."""
        self._call("PUT", self._url(key), data, {"content-type": "application/octet-stream"})

    def get(self, key: str) -> bytes:
        """Download one object."""
        return self._call("GET", self._url(key)).content

    def delete(self, key: str) -> None:
        """Delete one object (nothing happens when it is not there)."""
        self._call("DELETE", self._url(key))

    def list(self, prefix: str = "") -> list[dict]:
        """The objects whose name starts with prefix: [{"key", "size", "at"}], oldest first. Up to 10,000."""
        out, token = [], ""
        for _ in range(10):
            q = "list-type=2&max-keys=1000" + (f"&prefix={quote(prefix, safe='')}" if prefix else "") + (f"&continuation-token={quote(token, safe='')}" if token else "")
            r = self._call("GET", self._url(query=q))
            try:
                root = ET.fromstring(r.content)  # noqa: S314  see the import
            except ET.ParseError:
                raise Refused("The bucket's answer cannot be read: is this an S3 endpoint?") from None
            for c in root.iter(f"{NS}Contents"):
                out.append({"key": c.findtext(f"{NS}Key", ""), "size": int(c.findtext(f"{NS}Size", "0") or 0), "at": c.findtext(f"{NS}LastModified", "")})
            token = root.findtext(f"{NS}NextContinuationToken", "")
            if root.findtext(f"{NS}IsTruncated", "false") != "true" or not token:
                break
        return sorted(out, key=lambda x: (x["at"], x["key"]))


def _why(r: httpx.Response) -> str:
    code = ""
    try:
        code = ET.fromstring(r.content).findtext("Code", "")  # noqa: S314  see the import
    except ET.ParseError:
        pass
    words = {"NoSuchBucket": "This bucket does not exist.", "AccessDenied": "The access key may not do this in this bucket.",
             "InvalidAccessKeyId": "This access key is not known there.", "SignatureDoesNotMatch": "The secret key is wrong.",
             "RequestTimeTooSkewed": "The clock of this server and the clock of the S3 endpoint differ: check the time (NTP)."}
    return words.get(code) or f"The S3 endpoint refused it ({r.status_code}{', ' + code if code else ''})."
