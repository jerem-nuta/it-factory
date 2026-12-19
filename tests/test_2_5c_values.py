"""2.5c: one box for each value, with a + (Jerem, 18 December 17:08: "To enter dns or others add a + to add a new value but not ip space and ip2").

The control is frontend/src/values.tsx, tried in a browser (checks/2.5c). Here: no page asks for several values in one box any more.
"""

import re

from front import every, files

TOGETHER = re.compile(r"separated by|one per line", re.I)
# a file of many lines, and the choices of a list in a form (200 at most, pasted from a sheet): one box, one value on each line
FILES = {"pages/DemandForms.tsx": ["The choices, one per line"], "places.tsx": ["countries (separated by ;)"], "pages/SubnetImport.tsx": ["', separated by '"],
         "models.ts": ["Category IDs, separated by commas"]}  # models.ts: the words of Nutanix's own file, the box is ours


def test_no_box_asks_for_several_values():
    left = []
    for name, f in files().items():
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("//"):
                continue
            for m in TOGETHER.finditer(line):
                near = line[max(0, m.start() - 60):m.end() + 60]
                if not any(ok in near for ok in FILES.get(name, [])):
                    left.append(f"{name}:{n}: {near.strip()}")
    assert left == []


def test_every_place_that_had_several_values_has_the_control():
    app = every()
    add = lambda what: len(re.findall(r"""add(?:: |=)['"`{]+""" + re.escape(what), app))  # noqa: E731  add: 'Add …' in code, add="Add …" on an element
    for what in ("Add a DNS server", "Add an NTP server", "Add an address", "Add a prefix", "Add an OU", "Add a choice", "Add a port to ", "Add an IP address", "Add a VLAN", "Add a value to "):
        assert add(what), what
    assert add("Add a DNS server") == 3  # DNS, a cluster to deploy, Ask for a subnet
    assert 'add="Add a region"' in files()["clouds.tsx"].read_text(encoding="utf-8")
    assert 'add="Add a country"' in files()["places.tsx"].read_text(encoding="utf-8")
