r"""Read Nutanix's own Python packages and say what the calls of IT Factory look like in them (2.5a).

On a PC with the internet (the packages are read as text, nothing of them is run or installed):

    mkdir -p /tmp/nutanix && pip download --no-deps -d /tmp/nutanix ntnx-networking-py-client ntnx-clustermgmt-py-client ntnx-vmm-py-client \
        ntnx-prism-py-client ntnx-microseg-py-client ntnx-datapolicies-py-client ntnx-volumes-py-client
    python3 tools/nutanix_api.py /tmp/nutanix             what these packages change for IT Factory, or "nothing changed"
    python3 tools/nutanix_api.py /tmp/nutanix --write     keep them as the reference of the tests: tests/nutanix-v4.json
    python3 tools/nutanix_api.py /tmp/nutanix --projects  the same for the areas of PROJECTS (prism 4.4, vmm 4.3 and microseg 4.3): tests/nutanix-v4-projects.json

The calls are those of itfactory/ntnxapi.py. For each: is it still there, the fields it takes, their kind, the values they accept, the
fields that are needed, the longest text and the pattern of a text. The comparison ends with 1 when a call or a field IT Factory uses
is gone or has new limits: a GitLab job can run it every week and open a ticket.
"""

import ast
import json
import pathlib
import re
import sys
import warnings
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEPT = ROOT / "tests" / "nutanix-v4.json"
warnings.simplefilter("ignore", SyntaxWarning)  # the patterns of the packages are written without doubling their backslashes


def calls() -> list[tuple[str, str, str]]:
    """The table CALLS of itfactory/ntnxapi.py, read without importing the application."""
    tree = ast.parse((ROOT / "itfactory" / "ntnxapi.py").read_text())
    return next(list(ast.literal_eval(n.value)) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CALLS")


def literal(text: str, name: str) -> dict:
    """The dict a model gives a name, such as attribute_map."""
    m = re.search(name + r" = (\{.*?\n    \})", text, re.S)
    return ast.literal_eval(m[1]) if m else {}


def model(text: str) -> tuple[str, dict] | None:
    """One model: its name, and its fields with their limits, or the values of an enumeration."""
    m = re.search(r"def _initialize_object_type\(self\):\s+return '([^']+)'", text)
    if not m:
        return None
    if "Allowed enum values" in text:
        return m[1], {"values": sorted(v for v in re.findall(r'^    _?[A-Z][A-Z0-9_]* = "([^"]+)"$', text, re.M) if not v.startswith("$"))}
    kinds, names = literal(text, "swagger_types"), literal(text, "attribute_map")
    fields = {}
    for py, api in names.items():
        if py in ("_reserved", "_object_type", "_unknown_fields", "links", "tenant_id"):
            continue
        f = {"kind": kinds.get(py, "object")}
        if f["kind"].startswith(("OneOf", "list[OneOf")):
            doc = re.search(r"@property\s+def " + py + r"\(self\):\s+\"\"\"(.*?)\"\"\"", text, re.S)
            f = {"kind": "one of", "of": sorted(set(re.findall(r"models\.([\w.]+)`", doc[1] if doc else "")))} | ({"many": True} if kinds[py].startswith("list") else {})
        s = re.search(r"@" + py + r"\.setter(.*?)(?=\n    @|\n    def _|\Z)", text, re.S)
        body = s[1] if s else ""
        if f"Invalid value for `{py}`, must not be `None`" in body:
            f["needed"] = True
        for limit, word in (("max", ">"), ("min", "<")):
            n = re.search(r"len\(" + py + r"\) " + word + r" (\d+)", body) or re.search(r"\b" + py + r" " + word + r" (\d+)", body)
            if n:
                f[limit] = int(n[1])
        p = re.search(r"re\.search\((r?'(?:[^'\\]|\\.)*')", body)
        if p:
            f["pattern"] = ast.literal_eval(p[1])
        fields[api] = f
    return m[1], {"fields": fields}


def package(path: pathlib.Path) -> dict:
    """One wheel: its area, its version, its models and its calls, with the type of each body."""
    out = {"models": {}, "calls": {}}
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not n.endswith(".py"):
                continue
            t = z.read(n).decode("utf-8", "replace")
            if "/models/" in n:
                got = model(t)
                if got:
                    out["models"][got[0]] = got[1]
            elif "/api/" in n:
                for part in re.split(r"\n    def ", t)[1:]:
                    a = re.search(r"call_api\(\s*'/api/([a-z]+)/(v[\d.ab]+)/([^']+)',\s*'([A-Z]+)'", part)
                    if not a:
                        continue
                    b = re.search(r":type body:\s+:class:`~?\w+\.models\.([\w.]+)`", part)
                    heads = sorted(h for h, py in set(re.findall(r"header_params\['([\w-]+)'\] = params\['(\w+)'\]", part))
                                   if h not in ("Accept", "Content-Type") and f"required parameter '{py}' is set" in part)
                    out["area"], out["version"] = a[1], a[2]
                    out["calls"][f"{a[4]} {a[1]} {a[3]}"] = {"body": b[1] if b else "", "headers": heads, "query": sorted(set(re.findall(r"query_params\.append\(\('([^']+)'", part)))}
    return out


def needed(models: dict, start: list[str]) -> dict:
    """The models reached from the bodies of the calls used."""
    out, todo = {}, list(start)
    while todo:
        k = todo.pop()
        if not k or k in out or k not in models:
            continue
        out[k] = models[k]
        for f in models[k].get("fields", {}).values():
            todo += f.get("of", []) + re.findall(r"[a-z]\w*\.v\d[\w.]*", f["kind"])
    return dict(sorted(out.items()))


def read(folder: pathlib.Path) -> dict:
    """What the packages of a folder say of the calls of IT Factory."""
    pk = [package(p) for p in sorted(folder.glob("ntnx_*.whl"))]
    if not pk:
        sys.exit(f"No package of Nutanix in {folder}: see the first lines of this file.")
    every, models = {}, {}
    for p in pk:
        every |= p["calls"]
        models |= p["models"]
    used = {f"{m} {a} {path}": every.get(f"{m} {a} {path}") for m, a, path in calls()}
    return {"versions": {p["area"]: p["version"] for p in pk}, "calls": used, "models": needed(models, [c["body"] for c in used.values() if c])}


def compare(old: dict, new: dict) -> tuple[list[str], list[str]]:
    """What breaks IT Factory, and what is only new."""
    bad, more = [], []
    for k, c in old["calls"].items():
        n = new["calls"].get(k)
        if n is None:
            bad.append(f"the call {k} is gone")
            continue
        bad += [f"{k}: now needs the header {h}" for h in n["headers"] if h not in c["headers"]]
    for name, m in old["models"].items():
        n = new["models"].get(name)
        if n is None:
            bad.append(f"the object {name} is gone")
            continue
        gone = [v for v in m.get("values", []) if v not in n.get("values", [])]
        bad += [f"{name}: the value {v} is gone" for v in gone]
        more += [f"{name}: new value {v}" for v in n.get("values", []) if v not in m.get("values", [])] if "values" in m else []
        for f, d in m.get("fields", {}).items():
            g = n.get("fields", {}).get(f)
            if g is None:
                bad.append(f"{name}: the field {f} is gone")
                continue
            for k in ("kind", "needed", "max", "min", "pattern"):
                if d.get(k) != g.get(k):  # a longer text, or a field no longer needed, breaks nothing
                    wider = (k == "max" and (g.get(k) or 10 ** 9) > (d.get(k) or 10 ** 9)) or (k in ("needed", "min", "pattern") and not g.get(k))
                    (more if wider else bad).append(f"{name}.{f}: {k} was {d.get(k, 'nothing')}, is {g.get(k, 'nothing')}")
        for f, g in n.get("fields", {}).items():
            if f not in m.get("fields", {}):
                (bad if g.get("needed") else more).append(f"{name}: new field {f}" + (", and it is needed" if g.get("needed") else ""))
    return bad, more


def main() -> int:
    """Compare, or keep."""
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    new = read(pathlib.Path(args[0]))
    print("Packages read: " + ", ".join(f"{a} {v}" for a, v in sorted(new["versions"].items())))
    if "--projects" in sys.argv:  # 2.6k
        areas = ("prism", "vmm", "microseg")
        out = {k: {n: x for n, x in new[k].items() if n.split(" ")[-2 if k == "calls" else 0].split(".")[0] in areas and x} for k in ("calls", "models", "versions")}
        KEPT.with_name("nutanix-v4-projects.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
        print(f"tests/nutanix-v4-projects.json written: {len(out['calls'])} calls, {len(out['models'])} objects")
        return 0
    if "--write" in sys.argv:
        gone = [k for k, c in new["calls"].items() if c is None]
        if gone:
            sys.exit("These calls are not in the packages: " + "; ".join(gone))
        KEPT.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n")
        print(f"{KEPT.relative_to(ROOT)} written: {len(new['calls'])} calls, {len(new['models'])} objects")
        return 0
    bad, more = compare(json.loads(KEPT.read_text()), new)
    for x in bad:
        print("  CHANGED  " + x)
    for x in more:
        print("  new      " + x)
    print("IT Factory must be looked at: something it uses changed." if bad else "Nothing IT Factory uses changed." + (" What is new is not needed." if more else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
