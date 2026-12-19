"""2.0: replication and copies. The encrypted export to S3, the copies of the app, the standby and streaming status.

A small HTTPS server stands for Nutanix Objects: it keeps the objects in memory and checks the signature of every
request (Signature Version 4, path-style), as an S3 endpoint does."""

import argparse
import datetime as dt
import hashlib
import ipaddress
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from xml.sax.saxutils import escape

import pytest
from conftest import audit
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from itfactory import __main__ as cli
from itfactory import db, dbmove, replication, s3, web

ACCESS, SECRET, PASSWORD = "AKLAB0001", "Lab-Secret-Key-0123456789", "Export-Passw0rd-2026"


def test_signature_is_the_one_aws_computes():
    """Vectors computed with botocore (AWS's own library) for the same requests."""
    when = dt.datetime(2026, 12, 14, 15, 30, tzinfo=dt.timezone.utc)
    put = s3.sign("PUT", "https://objects.lab:9440/it-factory-exports/lab/it-factory-2026-12-14-153000-a1b2.itfactory", {"content-type": "application/octet-stream"},
                  hashlib.sha256(b"hello").hexdigest(), "AKIAEXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1", when)
    assert put["authorization"].endswith("Signature=79fd7bee6a83ef2332c9f46f523dc8ce0c3ca5693431f172500067402fded0fa")
    lst = s3.sign("GET", "https://objects.lab/it-factory-exports?list-type=2&max-keys=1000&prefix=lab%2F", {}, s3.EMPTY, "AKIAEXAMPLE",
                  "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "us-east-1", when)
    assert lst["authorization"].endswith("Signature=15cd7da4f3939fda0e4d9f58faa51f71100a60400defda67ac45a78d0cccfdd5")


def _cert(name, key, issuer, ikey, ca):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])).issuer_name(issuer)
         .public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
         .not_valid_after(now + dt.timedelta(days=30)).add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if not ca:
        b = b.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
    return b.sign(ikey, hashes.SHA256())


@pytest.fixture
def objects(tmp_path, monkeypatch):
    """The stand-in S3 endpoint: bucket "it-factory-lab" only, objects in memory."""
    rk, lk = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    root = _cert("OBJECTS-ROOT", rk, x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "OBJECTS-ROOT")]), rk, True)
    (tmp_path / "c.pem").write_bytes(_cert("objects", lk, root.subject, rk, False).public_bytes(serialization.Encoding.PEM))
    (tmp_path / "k.pem").write_bytes(lk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    box = {"store": {}, "calls": [], "bad": 0}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self, code, body=b"", ctype="application/xml"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _go(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
            url = f"https://{self.headers['Host']}{self.path}"
            signed = [x for x in self.headers["Authorization"].split("SignedHeaders=")[1].split(",")[0].split(";") if x not in ("host", "x-amz-date", "x-amz-content-sha256")]
            when = dt.datetime.strptime(self.headers["x-amz-date"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
            want = s3.sign(self.command, url, {k: self.headers[k] for k in signed}, hashlib.sha256(body).hexdigest() if body else s3.EMPTY, ACCESS, SECRET, "us-east-1", when)
            box["calls"].append((self.command, self.path))
            if want["authorization"] != self.headers["Authorization"] or self.headers["x-amz-content-sha256"] != (hashlib.sha256(body).hexdigest() if body else s3.EMPTY):
                box["bad"] += 1
                return self._reply(403, b"<Error><Code>SignatureDoesNotMatch</Code></Error>")
            p = urlsplit(self.path)
            parts = p.path.lstrip("/").split("/", 1)
            if parts[0] != "it-factory-lab":
                return self._reply(404, b"<Error><Code>NoSuchBucket</Code></Error>")
            key = parts[1] if len(parts) > 1 else ""
            if self.command == "PUT":
                box["store"][key] = (body, dt.datetime.now(dt.timezone.utc))
                return self._reply(200)
            if self.command == "DELETE":
                box["store"].pop(key, None)
                return self._reply(204)
            if key:
                return self._reply(200, box["store"][key][0], "application/octet-stream") if key in box["store"] else self._reply(404, b"<Error><Code>NoSuchKey</Code></Error>")
            pre = parse_qs(p.query).get("prefix", [""])[0]
            items = "".join(f"<Contents><Key>{escape(k)}</Key><LastModified>{v[1].isoformat()}</LastModified><Size>{len(v[0])}</Size></Contents>"
                            for k, v in sorted(box["store"].items()) if k.startswith(pre))
            return self._reply(200, f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated>{items}</ListBucketResult>'.encode())

        do_GET = do_PUT = do_DELETE = _go

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "c.pem", tmp_path / "k.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "check_target", lambda url: None)
    box["endpoint"] = f"https://127.0.0.1:{srv.server_address[1]}"
    box["root"] = root.public_bytes(serialization.Encoding.PEM).decode()
    yield box
    srv.shutdown()


def settings(o, **more):
    return {"on": True, "endpoint": o["endpoint"], "bucket": "it-factory-lab", "prefix": "lab", "region": "us-east-1", "access": ACCESS, "secret": SECRET,
            "password": PASSWORD, "every": 24, "at": "02", "keep": 2} | more


def test_s3_settings_are_checked_and_secrets_never_shown(maint, user, objects):
    assert user.get("/api/replication").status_code == 403
    assert user.put("/api/replication/s3", json=settings(objects)).status_code == 403
    assert "https" in maint.put("/api/replication/s3", json=settings(objects, endpoint="http://objects.lab")).json()["error"]
    assert "bucket name" in maint.put("/api/replication/s3", json=settings(objects, bucket="A_b")).json()["error"]
    assert "12 characters" in maint.put("/api/replication/s3", json=settings(objects, password="short")).json()["error"]
    assert "export password" in maint.put("/api/replication/s3", json=settings(objects, password="")).json()["error"]
    r = maint.put("/api/replication/s3", json=settings(objects))
    assert r.status_code == 200, r.text
    v = maint.get("/api/replication").json()["s3"]
    assert v["hasSecret"] and v["hasPassword"] and v["bucket"] == "it-factory-lab" and v["next"] and "secret" not in v and "password" not in v
    # saving again without retyping the keys keeps them
    assert maint.put("/api/replication/s3", json=settings(objects, secret="", password="", keep=3)).status_code == 200
    assert maint.get("/api/replication").json()["s3"]["hasSecret"] and maint.get("/api/replication").json()["s3"]["keep"] == 3
    log = "\n".join(audit())
    assert "S3 export settings changed" in log and SECRET not in log and PASSWORD not in log
    assert SECRET not in str(maint.state()) and PASSWORD not in str(maint.state())


def test_test_the_bucket_then_export_keep_and_restore(maint, objects):
    assert maint.post("/api/certificates/trust", json={"pem": objects["root"]}).status_code == 200
    maint.put("/api/replication/s3", json=settings(objects, secret="wrong-secret"))
    assert "secret key is wrong" in maint.post("/api/replication/s3/test").json()["error"]
    objects["bad"] = 0  # that one was refused on purpose; every call from here on must be signed right
    maint.put("/api/replication/s3", json=settings(objects))
    r = maint.post("/api/replication/s3/test")
    assert r.status_code == 200, r.text
    assert objects["store"] == {} and [c[0] for c in objects["calls"][-3:]] == ["PUT", "GET", "DELETE"]

    keys = []
    for _ in range(3):
        r = maint.post("/api/replication/s3/export")
        assert r.status_code == 200, r.text
        keys.append(r.json()["key"])
        objects["store"][keys[-1]] = (objects["store"][keys[-1]][0], objects["store"][keys[-1]][1] - dt.timedelta(minutes=10 - len(keys)))  # in order
    assert all(k.startswith("lab/it-factory-") and k.endswith(".itfactory") for k in keys)
    assert sorted(objects["store"]) == sorted(keys[1:])  # keep 2: the oldest was deleted
    listed = maint.post("/api/replication/s3/list").json()["objects"]
    assert [o["key"] for o in listed] == [keys[2], keys[1]]
    v = maint.get("/api/replication").json()["s3"]
    assert v["lastKey"] == keys[2] and v["lastSize"] > 0 and v["lastErr"] == ""
    assert objects["bad"] == 0
    assert "Export sent to S3" in "\n".join(audit())

    # the copy is the backup file of the Database page: locked with the export password, secrets still under the master key
    data = objects["store"][keys[2]][0]
    with pytest.raises(Exception, match="Wrong backup password"):
        dbmove.read_backup(data, "another-password-1")
    assert dbmove.read_backup(data, PASSWORD)["app"] == "itfactory"
    counts = dbmove.restore(db.db.engine, data, PASSWORD)
    assert counts["setting"] >= 1


@pytest.mark.parametrize("folder", ["lab", "lab/", "/lab/"])
def test_a_new_server_finds_the_exports_in_their_folder(maint, objects, monkeypatch, capsys, tmp_path, folder):
    """2.5e: scripts/rebuild.sh asks for the folder, and a person types it without its last slash."""
    from itfactory import __main__ as cli
    maint.post("/api/certificates/trust", json={"pem": objects["root"]})
    maint.put("/api/replication/s3", json=settings(objects))
    key = maint.post("/api/replication/s3/export").json()["key"]
    (tmp_path / "ca.pem").write_text(objects["root"])
    for k, v in {"S3_ENDPOINT": objects["endpoint"], "S3_BUCKET": "it-factory-lab", "S3_PREFIX": folder, "S3_ACCESS_KEY": ACCESS, "S3_SECRET_KEY": SECRET, "S3_CA_FILE": str(tmp_path / "ca.pem")}.items():
        monkeypatch.setenv(k, v)
    cli.s3_list(None)
    assert key in capsys.readouterr().out


def test_a_failed_export_says_why(maint, objects):
    maint.post("/api/certificates/trust", json={"pem": objects["root"]})
    maint.put("/api/replication/s3", json=settings(objects, bucket="no-such-bucket"))
    assert "does not exist" in maint.post("/api/replication/s3/export").json()["error"]
    v = maint.get("/api/replication").json()["s3"]
    assert "does not exist" in v["lastErr"] and v["lastTry"]
    assert "Export to S3 failed" in "\n".join(audit())


def test_the_schedule_takes_each_slot_once(maint, objects):
    maint.put("/api/replication/s3", json=settings(objects, every=6, at="00"))
    t = dt.datetime(2026, 12, 14, 7, 1, tzinfo=dt.timezone.utc)
    with db.session() as s:
        assert replication.due(s, t)
        s.commit()
    with db.session() as s:
        assert not replication.due(s, t + dt.timedelta(minutes=1))  # the same slot: another copy of IT Factory gets False
        assert replication.due(s, t + dt.timedelta(hours=6))
        s.commit()
    maint.put("/api/replication/s3", json=settings(objects, on=False))
    with db.session() as s:
        assert not replication.due(s, t + dt.timedelta(days=2))


def test_copies_of_the_app_say_they_are_alive(maint, monkeypatch):
    t = dt.datetime.now(dt.timezone.utc)
    with db.session() as s:
        replication.heartbeat(s, t)
        s.commit()
    monkeypatch.setattr(replication, "me", lambda: "it-factory-b")
    monkeypatch.setattr(replication, "__version__", "1.9b")
    with db.session() as s:
        replication.heartbeat(s, t - dt.timedelta(minutes=10))
        s.commit()
    monkeypatch.undo()
    cs = maint.state()["copies"]
    assert [(x["name"] == replication.me(), x["alive"]) for x in cs if x["me"]] == [(True, True)]
    other = next(x for x in cs if x["name"] == "it-factory-b")
    assert other["v"] == "1.9b" and not other["alive"]


def test_streaming_and_standby_status(maint):
    st = maint.get("/api/replication").json()["streaming"]
    assert st["role"] in ("alone", "primary") and st["replicas"] == []
    cli.standby_note(argparse.Namespace(ok=True, to="it-factory-b.emeagso2026.local", mode="restore", detail="it-factory-2026-12-14-0200.dump restored"))
    sb = maint.get("/api/replication").json()["standby"]
    assert sb["ok"] and sb["to"] == "it-factory-b.emeagso2026.local" and "restored" in sb["detail"]
    assert "Standby copy sent" in "\n".join(audit())
