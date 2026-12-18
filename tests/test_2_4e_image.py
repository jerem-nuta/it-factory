"""2.4e: the image of IT Factory builds again.

The Dockerfile installs ready-made wheels only (--only-binary=:all:), so a package that PyPI publishes as a source package alone stopped
the build of 2.4a to 2.4d: pyVmomi 8.0.3.0.1. Such a package is marked "a source package" in requirements.txt and listed after
--no-binary in the Dockerfile; these tests keep both lists the same, with no network.
"""

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _pip_line() -> str:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ")
    lines = [x for x in text.splitlines() if "pip install" in x and "requirements.txt" in x]
    assert len(lines) == 1, "one pip install of requirements.txt in the Dockerfile"
    return lines[0]


def _source_packages() -> set[str]:
    out = set()
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        name, _, comment = line.partition("#")
        if "source package" in comment and "==" in name:
            out.add(name.split("==")[0].strip().lower())
    return out


def test_wheels_only_but_the_source_packages():
    line = _pip_line()
    assert "--only-binary=:all:" in line  # nothing built in the image unless it must be
    allowed = {x.lower() for m in re.findall(r"--no-binary=(\S+)", line) for x in m.split(",")}
    assert ":all:" not in allowed
    assert allowed == _source_packages() == {"pyvmomi"}


def test_the_mirror_note_names_what_a_source_build_needs():
    line = next(x for x in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines() if x.startswith("pyvmomi=="))
    assert "setuptools" in line and "wheel" in line  # the build of pyVmomi takes them from the same index: they must be in the mirror
    guide = (ROOT / "DEPLOYMENT.md").read_text(encoding="utf-8")
    assert "--no-binary=pyvmomi" in guide and "`setuptools` and `wheel`" in guide
