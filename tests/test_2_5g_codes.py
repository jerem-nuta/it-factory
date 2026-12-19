"""2.5g: a phone code accepted only after several tries (Jerem, 19 December 09:56): the clocks are said, a code is never accepted for it."""

import pathlib
import shutil
import subprocess

from conftest import Browser, audit
from test_monitoring import now_code, rules

from itfactory import totp

HERE = pathlib.Path(__file__).resolve().parents[1]
KEY = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_a_code_of_another_minute_says_how_far_the_clocks_are():
    at = 1_800_000_000
    assert totp.apart(KEY, totp.code_at(KEY, at // 30 + 3), at) == 90, "the phone is 90 s ahead"
    assert totp.apart(KEY, totp.code_at(KEY, at // 30 - 4), at) == -120
    assert totp.apart(KEY, totp.code_at(KEY, at // 30 + 1), at) is None, "one step is the code of now: check() takes it"
    assert totp.apart(KEY, totp.code_at(KEY, at // 30 + 25), at) is None, "past 10 minutes: only a wrong code"
    assert totp.check(KEY, totp.code_at(KEY, at // 30 + 3), 0, at) is None, "said, never accepted"
    assert "about 90 seconds ahead of" in totp.apart_words(90) and "about 2 minutes behind" in totp.apart_words(-120)


def test_sign_in_says_it_and_activity_keeps_it(admin):
    rules(admin, "admin")
    b = Browser()
    key = b.login("alice").json()["key"]
    assert b.post("/api/login/code", json={"code": now_code(key)}).status_code == 200
    c = Browser()
    assert c.login("alice").json() == {"code": "ask"}
    r = c.post("/api/login/code", json={"code": now_code(key, 4)})
    assert r.status_code == 401 and "Your phone is about 2 minutes ahead of the server" in r.text, r.text
    assert any("Wrong phone code (the phone is +120 s from the server)" in x for x in audit())
    assert c.post("/api/login/code", json={"code": now_code(key, 1)}).status_code == 200, "a right code still works (the one of now was used just before)"


def test_check_sh_looks_at_the_clock():
    s = (HERE / "scripts" / "check.sh").read_text()
    assert "timedatectl show -p NTPSynchronized --value" in s and "chronyc -n tracking" in s and 'say "the clock is set by a time server" no' in s
    assert subprocess.run([shutil.which("bash") or "/bin/bash", "-n", str(HERE / "scripts" / "check.sh")]).returncode == 0
