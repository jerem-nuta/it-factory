"""2.3c: Check what people paste.

Jerem, 15 December: "a linter wherever YAML, JSON, unattended scripts or cloud-init are pasted or uploaded". Shown as you type
(the line, the column, the problem in plain words, a fix when there is one), and checked again on the server, which decides.

    check(kind, text) -> {"kind", "ok", "problems": [{"line", "col", "level": "error" or "warning", "msg", "fix"}], "fixed"}

Kinds: json (strict, duplicate names refused), yaml (safe load only; tabs, duplicate keys and too many aliases refused),
cloud-init (the "#cloud-config" first line, then the cloud-init JSON schema, kept in itfactory/data), shell (bash -n, then
ShellCheck), unattend (Windows autounattend.xml: well-formed, no DOCTYPE, the unattend namespace, the passes in order) and
kickstart (sections closed by %end, known commands; ksvalidator too when it is installed). "fixed" is the whole text with a
fix applied, when there is one (tabs to spaces, curly quotes to straight ones).

A pasted text is never run: bash -n only reads, ShellCheck only reads. Secrets found in a text are refused: private keys, tokens,
an Authorization header, and literal values of password, token or secret keys. A placeholder ({{ field }}, ${VAR}, {var.name},
<value>, ****) is not a secret. Every checker ships in the image: nothing leaves the lab.
"""

import difflib
import functools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

import yaml
from lxml import etree

KINDS = {"json": "JSON", "yaml": "YAML", "cloud-init": "cloud-init", "shell": "Shell script", "unattend": "Windows autounattend.xml", "kickstart": "Kickstart"}
MOST = 512 * 1024  # characters
ALIASES = 50  # YAML aliases (*name) in one text: more is how a few lines grow into gigabytes
PROBLEMS = 60  # shown at most
SCHEMA = pathlib.Path(__file__).parent / "data" / "cloud-init-schema-v1.json"


def _p(line: int, col: int, msg: str, level: str = "error", fix: str = "") -> dict:
    return {"line": max(1, int(line)), "col": max(1, int(col)), "level": level, "msg": msg, "fix": fix}


def _at(text: str, pos: int) -> tuple[int, int]:
    """Line and column (from 1) of a position in the text."""
    line = text.count("\n", 0, pos) + 1
    return line, pos - (text.rfind("\n", 0, pos) + 1) + 1


# ---------- secrets

PLACEHOLDER = re.compile(r"""^(\{\{.*\}\}|\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_]*|\{var\.[A-Za-z0-9_.]+\}|<[^<>]*>|%[A-Za-z_]+%|\*+|x+|X+|\.\.\.|null|none|None|~|true|false|yes|no)$""")
SECRET_WORDS = r"(?:password|passwd|passphrase|pwd|secret|token|api[_-]?key|apikey|access[_-]?key|private[_-]?key)"  # noqa: S105
SECRET_KEY = re.compile(r"""(?i)(?<![A-Za-z0-9])["']?([A-Za-z0-9_.-]*""" + SECRET_WORDS + r"""[A-Za-z0-9_.-]*)["']?[ \t]*(=|:)[ \t]*("[^"\n]*"|'[^'\n]*'|[^\s,;&}\]#]+)""")
NOT_SECRET_ENDS = "required|length|policy|expire|expiry|expiration|age|file|path|url|uri|hint|type|mode|id|name|count|min|max|enabled|auth"  # noqa: S105
NOT_SECRET_KEY = re.compile(r"(?i)(lock_?passwd|passwordless|publickeytoken|^nopasswd$|(" + NOT_SECRET_ENDS + r")$)")
TOKENS = [
    (re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"), "A private key. Keep it in the vault, as the SSH key of an account, never in a pasted text."),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "An AWS access key. Keep it in the vault, and use a placeholder here."),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "A GitHub token. Keep it in the vault, and use a placeholder here."),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b"), "A GitLab token. Keep it in the vault, and use a placeholder here."),
    (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"), "A Slack token. Keep it in the vault, and use a placeholder here."),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "A signed token (JWT). Keep it in the vault, and use a placeholder here."),
    (re.compile(r"(?i)\bauthorization[\"']?\s*[:=]\s*[\"']?(?:basic|bearer|negotiate|ntlm)\s+[A-Za-z0-9+/=._~-]{8,}"),
     "An Authorization header with its credentials. The sign-in comes from a vault account: leave the header out."),
    (re.compile(r"(?i)(?:^|\s)(?:-u|--user)\s+[\"']?[^\s:\"']+:(?!\$|\{\{|<)[^\s\"']+"), "A user and its password (curl -u). The sign-in comes from a vault account: leave it out."),
    (re.compile(r"(?i)\bsshpass\s+-p\s*\S+"), "A password on the command line (sshpass -p). Use a vault account."),
    (re.compile(r"(?i)\b(?:https?|ftp|ssh|smb|postgres(?:ql)?|mysql|mongodb|redis|amqp)://[^\s/:@\"']+:(?!\$|\{\{|<)[^\s/@\"']+@"),
     "An address with a password in it (user:password@). Use a vault account."),
]
HASH = re.compile(r"^\$(?:1|2[aby]?|5|6|y|gy|7|argon2(?:id|i|d)?)\$")


def _unquote(v: str) -> str:
    v = v.strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def secrets(text: str) -> list[dict]:
    """The secrets in a text, as problems. A password hash is a warning: it can be cracked offline."""
    out, seen = [], set()
    for rx, msg in TOKENS:
        for m in rx.finditer(text):
            line, col = _at(text, m.start())
            if line not in seen:
                seen.add(line)
                out.append(_p(line, col, msg) | {"secret": True})
    for m in SECRET_KEY.finditer(text):
        key, value = m.group(1), _unquote(m.group(3)).strip()
        line, col = _at(text, m.start(3))
        start = text.rfind("\n", 0, m.start()) + 1
        end = text.find("\n", m.end())
        whole, after = text[start:end if end >= 0 else len(text)], text[m.end():end if end >= 0 else len(text)]
        if line in seen or NOT_SECRET_KEY.search(key) or not re.search(r"[A-Za-z0-9]", value) or value.startswith(("{", "[")) or PLACEHOLDER.match(value) or re.fullmatch(r"\d{1,3}", value):
            continue
        if re.match(r"""["']?(\$\{[^}\n]*\}|\{\{|\{var\.)""", text[m.start(3):]):
            continue  # ${VAR}, {{ field }}, {var.name}
        if re.match(r"\s*(#|//|;|REM\b)", whole) and re.search(r"\S", after.split("#")[0] if not after.lstrip().startswith("#") else ""):
            continue  # words in a comment, such as "Password : plain text here", not a value
        seen.add(line)
        if HASH.match(value):
            out.append(_p(line, col, f"A password hash for {key}. It can be cracked offline: prefer an SSH key, or a placeholder filled from the vault.", "warning") | {"secret": True})
        else:
            out.append(_p(line, col, f"A password or a secret in clear, for {key}. Keep it in the vault, and use a placeholder here, such as {{{{ {_name(key)} }}}}.") | {"secret": True, "key": key})
    return out


def _name(key: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", key.lower()).strip("_")[:24] or "secret"


# ---------- JSON

JSON_WORDS = [
    ("Expecting ',' delimiter", "A comma is missing between two values."),
    ("Expecting ':' delimiter", "A colon is missing after a name."),
    ("Expecting property name enclosed in double quotes", "A name must be in double quotes. Or a comma is left before } or ]."),
    ("Expecting value", "A value is missing here. Or a comma is left before } or ]."),
    ("Illegal trailing comma", "A comma is left before } or ]: remove it."),
    ("Extra data", "Something follows the end of the JSON."),
    ("Unterminated string", "A text is not closed with a double quote."),
    ("Invalid control character", "A line break or a tab inside a text: write \\n or \\t."),
    ("Invalid \\escape", "A backslash must be doubled: \\\\."),
    ("Invalid \\uXXXX escape", "A \\u must be followed by 4 hexadecimal digits."),
]


class _Dup(ValueError):
    def __init__(self, key):
        super().__init__(key)
        self.key = key


def _pairs(items):
    seen = set()
    for k, _ in items:
        if k in seen:
            raise _Dup(k)
        seen.add(k)
    return dict(items)


def _no_constant(name):
    raise ValueError(f"constant {name}")


def check_json(text: str) -> tuple[list[dict], str]:
    """Strict JSON: duplicate names, NaN and curly quotes refused."""
    out, fixed = [], ""
    if re.search("[“”]", text):
        i = re.search("[“”]", text).start()
        out.append(_p(*_at(text, i), "Curly quotes: JSON needs straight double quotes.", fix="Change them to straight quotes."))
        fixed = re.sub("[“”]", '"', text)
    try:
        json.loads(text, object_pairs_hook=_pairs, parse_constant=_no_constant)
    except _Dup as e:
        hits = [m.start() for m in re.finditer(r'"' + re.escape(json.dumps(e.key, ensure_ascii=False)[1:-1]) + r'"\s*:', text)]
        out.append(_p(*_at(text, hits[1] if len(hits) > 1 else 0), f'The name "{e.key}" is twice in the same object: the second would win without a word.', fix="Keep one."))
    except json.JSONDecodeError as e:
        words = next((w for m, w in JSON_WORDS if e.msg.startswith(m)), e.msg + ".")
        out.append(_p(e.lineno, e.colno, words))
    except ValueError as e:
        if str(e).startswith("constant "):
            out.append(_p(1, 1, f"{str(e)[9:]} is not JSON: write a number, or null."))
    return out, fixed


# ---------- YAML

YAML_WORDS = [
    ("mapping values are not allowed here", "A colon here starts a new mapping. Put this text in quotes, or check the indentation."),
    ("could not find expected ':'", "A ':' is missing after a name, or this line is not indented like the ones around it."),
    ("found character '\\t' that cannot start any token", "A tab: YAML only takes spaces."),
    ("expected <block end>, but found", "The indentation does not line up with the lines above."),
    ("found undefined alias", "This alias (*name) has no anchor (&name) before it."),
    ("found unexpected end of stream", "A quoted text is not closed."),
    ("did not find expected key", "This line is not indented like the ones around it."),
    ("did not find expected '-' indicator", "A list item (-) is not indented like the others."),
    ("found a tab character that violates indentation", "A tab: YAML only takes spaces."),
    ("could not determine a constructor for the tag", "A tag (!!something) that a safe reader does not take."),
]


def _yaml_words(e: yaml.MarkedYAMLError) -> str:
    text = f"{e.problem or ''} {e.context or ''}"
    return next((w for m, w in YAML_WORDS if m in text), (e.problem or e.context or "This cannot be read").strip().capitalize() + ".")


def _tabs(text: str) -> tuple[list[dict], str]:
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        lead = re.match(r"[ \t]*", line).group(0)
        if "\t" in lead:
            out.append(_p(n, lead.index("\t") + 1, "A tab in the indentation: YAML only takes spaces.", fix="Change the tabs to spaces."))
    if not out:
        return [], ""
    return out[:5], "\n".join(re.sub(r"^[ \t]+", lambda m: m.group(0).replace("\t", "  "), line) for line in text.split("\n"))


def _dups(node, out: list) -> None:
    if isinstance(node, yaml.MappingNode):
        seen = {}
        for k, v in node.value:
            if isinstance(k, yaml.ScalarNode) and k.value != "<<":
                if k.value in seen:
                    out.append(_p(k.start_mark.line + 1, k.start_mark.column + 1, f"The key {k.value} is twice here: the second would win without a word.", fix="Keep one."))
                seen[k.value] = True
            _dups(v, out)
    elif isinstance(node, yaml.SequenceNode):
        for v in node.value:
            _dups(v, out)


def check_yaml(text: str) -> tuple[list[dict], str, list, list]:
    """Problems, a fixed text, the documents read, and their nodes (to find a line from a path)."""
    out, fixed = _tabs(text)
    if out:
        return out, fixed, [], []
    try:
        aliases = sum(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, Loader=yaml.SafeLoader))
        if aliases > ALIASES:
            return [_p(1, 1, f"{aliases} aliases (*name): {ALIASES} at most. Write the values out instead.")], "", [], []
        nodes = list(yaml.compose_all(text, Loader=yaml.SafeLoader))
        for n in nodes:
            _dups(n, out)
        if out:
            return out, "", [], nodes
        docs = list(yaml.load_all(text, Loader=yaml.SafeLoader))
    except yaml.MarkedYAMLError as e:
        mark = e.problem_mark or e.context_mark
        return [_p(mark.line + 1 if mark else 1, mark.column + 1 if mark else 1, _yaml_words(e))], "", [], []
    except yaml.YAMLError as e:
        return [_p(1, 1, f"This cannot be read as YAML: {e}")], "", [], []
    return [], "", docs, nodes


# ---------- cloud-init

@functools.cache
def _schema() -> dict:
    return json.loads(SCHEMA.read_text())


TYPES = {"string": "a text", "integer": "a whole number", "number": "a number", "boolean": "true or false", "array": "a list", "object": "a mapping (key: value)", "null": "empty"}


def _is(value, t: str) -> bool:
    return {"string": isinstance(value, str), "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, int | float) and not isinstance(value, bool), "boolean": isinstance(value, bool),
            "array": isinstance(value, list), "object": isinstance(value, dict), "null": value is None}.get(t, True)


def _what(value) -> str:
    return next((w for t, w in TYPES.items() if _is(value, t) and t != "number"), "this")


def _where(path: tuple) -> str:
    out = ""
    for p in path:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "the file"


def _validate(value, sch: dict, path: tuple, out: list, root: dict) -> None:
    """A part of JSON Schema draft 4, the part the cloud-init schema uses. Errors: (path, message, level)."""
    if not isinstance(sch, dict):
        return
    if "$ref" in sch:
        ref = sch["$ref"]
        if ref.startswith("#/$defs/"):
            _validate(value, root["$defs"].get(ref[8:], {}), path, out, root)
        return
    if sch.get("deprecated") and path:
        out.append((path, f"{_where(path)} is deprecated since cloud-init {sch.get('deprecated_version', '?')}. {sch.get('deprecated_description', '')}".strip(), "warning"))
    for sub in sch.get("allOf", []):
        _validate(value, sub, path, out, root)
    for key in ("anyOf", "oneOf"):
        if key in sch:
            tries = []
            for sub in sch[key]:
                errs: list = []
                _validate(value, sub, path, errs, root)
                if not [e for e in errs if e[2] == "error"]:
                    out.extend(e for e in errs if e[2] == "warning")
                    break
                tries.append(errs)
            else:
                best = min(tries, key=len) if tries else []
                out.extend(best[:3] if best else [(path, f"{_where(path)} has none of the forms cloud-init takes.", "error")])
    if "not" in sch:
        errs = []
        _validate(value, sch["not"], path, errs, root)
        if not [e for e in errs if e[2] == "error"]:
            out.append((path, f"{_where(path)} has a form cloud-init does not take here.", "error"))
    t = sch.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_is(value, x) for x in types):
            want = " or ".join(TYPES.get(x, x) for x in types)
            hint = ""
            if path and path[-1] == "permissions" and isinstance(value, int):
                hint = " Write it in quotes, such as '0644': without them YAML reads 0644 as the number 420."
            out.append((path, f"{_where(path)} must be {want}, not {_what(value)}.{hint}", "error"))
            return
    if "enum" in sch and value not in sch["enum"]:
        out.append((path, f"{_where(path)} must be one of: {', '.join(str(x) for x in sch['enum'][:12])}.", "error"))
    if isinstance(value, dict):
        props, pats = sch.get("properties", {}), sch.get("patternProperties", {})
        for k in sch.get("required", []):
            if k not in value:
                out.append((path, f"{_where(path)} needs {k}.", "error"))
        if len(value) < sch.get("minProperties", 0):
            out.append((path, f"{_where(path)} is empty.", "error"))
        for k, v in value.items():
            k = str(k)
            matched = False
            if k in props:
                _validate(v, props[k], path + (k,), out, root)
                matched = True
            for pat, sub in pats.items():
                if re.search(pat, k):
                    _validate(v, sub, path + (k,), out, root)
                    matched = True
            if not matched:
                extra = sch.get("additionalProperties", True)
                if extra is False:
                    near = difflib.get_close_matches(k, list(props), 1, 0.75)
                    out.append((path + (k,), f"{k} is not a cloud-init key{' here' if path else ''}." + (f" Did you mean {near[0]}?" if near else ""), "error"))
                elif isinstance(extra, dict):
                    _validate(v, extra, path + (k,), out, root)
    if isinstance(value, list):
        if len(value) < sch.get("minItems", 0):
            out.append((path, f"{_where(path)} is empty.", "error"))
        if "maxItems" in sch and len(value) > sch["maxItems"]:
            out.append((path, f"{_where(path)} has more than {sch['maxItems']} items.", "error"))
        items = sch.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(value):
                _validate(v, items, path + (i,), out, root)
        elif isinstance(items, list):
            for i, v in enumerate(value[: len(items)]):
                _validate(v, items[i], path + (i,), out, root)
        if sch.get("uniqueItems") and len({json.dumps(v, sort_keys=True, default=str) for v in value}) != len(value):
            out.append((path, f"{_where(path)} has the same item twice.", "warning"))
    if isinstance(value, str):
        if "pattern" in sch and not re.search(sch["pattern"], value):
            out.append((path, f"{_where(path)} does not have the expected form.", "error"))
    if isinstance(value, int | float) and not isinstance(value, bool):
        if "minimum" in sch and value < sch["minimum"]:
            out.append((path, f"{_where(path)} must be {sch['minimum']} or more.", "error"))
        if "maximum" in sch and value > sch["maximum"]:
            out.append((path, f"{_where(path)} must be {sch['maximum']} or less.", "error"))


def _mark(node, path: tuple):
    """Where a path is in the YAML: the start of its value."""
    for p in path:
        if isinstance(node, yaml.MappingNode):
            nxt = next((v for k, v in node.value if isinstance(k, yaml.ScalarNode) and k.value == str(p)), None)
            if nxt is None:
                break
            node = nxt
        elif isinstance(node, yaml.SequenceNode) and isinstance(p, int) and p < len(node.value):
            node = node.value[p]
        else:
            break
    return node.start_mark if node is not None else None


def _key_mark(node, path: tuple):
    """Where the last key of a path is written, for "not a cloud-init key"."""
    for i, p in enumerate(path):
        if isinstance(node, yaml.MappingNode):
            pair = next(((k, v) for k, v in node.value if isinstance(k, yaml.ScalarNode) and k.value == str(p)), None)
            if pair is None:
                break
            if i == len(path) - 1:
                return pair[0].start_mark
            node = pair[1]
        elif isinstance(node, yaml.SequenceNode) and isinstance(p, int) and p < len(node.value):
            node = node.value[p]
        else:
            break
    return node.start_mark if node is not None else None


def check_cloud_init(text: str) -> tuple[list[dict], str]:
    """The #cloud-config line, the YAML, then the cloud-init schema; SSH keys that do not look like keys."""
    lines = text.split("\n")
    first = lines[0].rstrip("\r ")
    if first.startswith("## template:") and len(lines) > 1:
        first = lines[1].rstrip("\r ")
    if first.startswith("#!"):
        return [_p(1, 1, "This is a script, not #cloud-config. Check it as a shell script, or start the file with #cloud-config.", "warning")], ""
    out = []
    fixed = ""
    if first != "#cloud-config":
        out.append(_p(1, 1, "The first line must be #cloud-config, alone: without it cloud-init does not read the file as cloud-config.", fix="Add #cloud-config as the first line."))
        fixed = "#cloud-config\n" + text
    problems, tabs_fixed, docs, nodes = check_yaml(text)
    if problems:
        if tabs_fixed:
            fixed = ("#cloud-config\n" if fixed else "") + tabs_fixed
        return out + problems, fixed
    if len(docs) != 1:
        return out + [_p(1, 1, "One document only: cloud-config has no ---.")], fixed
    doc = docs[0]
    if doc is None:
        return out + [_p(1, 1, "The file is empty after #cloud-config.", "warning")], fixed
    if not isinstance(doc, dict):
        return out + [_p(1, 1, "cloud-config is a mapping of keys, such as packages: and runcmd:.")], fixed
    errs: list = []
    _validate(doc, _schema(), (), errs, _schema())
    seen = set()
    for path, msg, level in errs:
        if (path, msg) in seen:
            continue
        seen.add((path, msg))
        mark = _key_mark(nodes[0], path) if "not a cloud-init key" in msg else _mark(nodes[0], path)
        out.append(_p(mark.line + 1 if mark else 1, mark.column + 1 if mark else 1, msg, level))
    for i, u in enumerate(doc.get("users") or [] if isinstance(doc.get("users"), list) else []):
        for j, key in enumerate(u.get("ssh_authorized_keys") or [] if isinstance(u, dict) and isinstance(u.get("ssh_authorized_keys"), list) else []):
            if isinstance(key, str) and not SSH_KEY.match(key.strip()):
                mark = _mark(nodes[0], ("users", i, "ssh_authorized_keys", j))
                out.append(_p(mark.line + 1, mark.column + 1, "This does not look like an SSH public key (ssh-ed25519 AAAA…).", "warning"))
    return out, fixed


SSH_KEY = re.compile(r"^(?:ssh-(?:ed25519|rsa|dss)|ecdsa-sha2-nistp(?:256|384|521)|sk-(?:ssh-ed25519|ecdsa-sha2-nistp256)@openssh\.com)\s+[A-Za-z0-9+/]+={0,2}(\s.*)?$")


# ---------- shell

def _tool(name: str) -> str | None:
    """A checker shipped in the image: on the PATH, or next to Python (the venv's bin, where pip puts ShellCheck)."""
    here = pathlib.Path(sys.executable).parent / name
    return str(here) if here.exists() else shutil.which(name)


def _run(args: list[str], text: str) -> subprocess.CompletedProcess | None:
    try:
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        return subprocess.run(args, input=text, capture_output=True, text=True, timeout=8, env=env, cwd=tempfile.gettempdir(), check=False)  # noqa: S603
    except (OSError, subprocess.TimeoutExpired):
        return None


def check_shell(text: str) -> list[dict]:
    """Bash -n (it reads, never runs), then ShellCheck, warnings and errors only."""
    out = []
    bash = _tool("bash")
    first = text.split("\n", 1)[0]
    dialect = "sh" if re.match(r"#!\s*/(usr/)?bin/(env\s+)?(sh|dash)\b", first) else "bash"
    if bash:
        r = _run([bash, "-n"], text)  # -n: read the commands, never run them
        if r is not None and r.returncode != 0:
            for m in re.finditer(r"line (\d+): (.*)", r.stderr):
                msg = m.group(2).replace("syntax error near unexpected token", "Unexpected")
                msg = msg.replace("syntax error: unexpected end of file", "The file ends too early: an if, a loop or a quote is not closed")
                out.append(_p(int(m.group(1)), 1, msg[0].upper() + msg[1:] + ("" if msg.endswith(".") else ".")))
    sc = _tool("shellcheck")
    if sc and not out:
        r = _run([sc, "-f", "json1", "-s", dialect, "-S", "warning", "-"], text)
        if r is not None and r.stdout.strip():
            try:
                found = json.loads(r.stdout).get("comments", [])
            except ValueError:
                found = []
            for c in found:
                level = "error" if c.get("level") == "error" else "warning"
                out.append(_p(c.get("line", 1), c.get("column", 1), f"{c.get('message', '')} (SC{c.get('code')})", level))
    return out


# ---------- Windows autounattend.xml

UNATTEND = "urn:schemas-microsoft-com:unattend"
PASSES = ["windowsPE", "offlineServicing", "generalize", "specialize", "auditSystem", "auditUser", "oobeSystem"]


def check_unattend(text: str) -> list[dict]:
    """Well-formed XML with no DOCTYPE, the unattend root, the passes and their order, no password in it."""
    m = re.search(r"<!(DOCTYPE|ENTITY)", text)
    if m:
        return [_p(*_at(text, m.start()), "A DOCTYPE or an ENTITY: not taken here. An answer file needs none.")]
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False)
    try:
        root = etree.fromstring(text.encode(), parser)
    except etree.XMLSyntaxError as e:
        line, col = e.position if getattr(e, "position", None) else (e.lineno or 1, 1)
        return [_p(line, col, f"Not well-formed XML: {e.msg}.")]
    out = []
    if etree.QName(root).localname != "unattend" or etree.QName(root).namespace != UNATTEND:
        out.append(_p(root.sourceline or 1, 1, f'The root must be <unattend xmlns="{UNATTEND}">.'))
        return out
    order = []
    for st in root.iterchildren(f"{{{UNATTEND}}}settings"):
        name = st.get("pass", "")
        if name not in PASSES:
            near = difflib.get_close_matches(name, PASSES, 1, 0.5)
            out.append(_p(st.sourceline or 1, 1, f'"{name}" is not a pass.' + (f" Did you mean {near[0]}?" if near else f" The passes: {', '.join(PASSES)}.")))
            continue
        if name in order:
            out.append(_p(st.sourceline or 1, 1, f"The pass {name} is there twice: Windows Setup reads one.", "warning"))
        order.append(name)
        for comp in st.iterchildren(f"{{{UNATTEND}}}component"):
            missing = [a for a in ("name", "processorArchitecture", "publicKeyToken", "language", "versionScope") if not comp.get(a)]
            if missing:
                out.append(_p(comp.sourceline or 1, 1, f"The component {comp.get('name', '')} has no {', '.join(missing)}.", "warning"))
    if order != sorted(order, key=PASSES.index):
        out.append(_p(root.sourceline or 1, 1, "The passes are not in the order Windows Setup runs them: " + ", ".join(p for p in PASSES if p in order) + ".", "warning"))
    for el in root.iter():
        if isinstance(el.tag, str) and etree.QName(el).localname.endswith("Password"):
            value = el.find(f"{{{UNATTEND}}}Value")
            if value is not None and (value.text or "").strip() and not PLACEHOLDER.match(value.text.strip()):
                out.append(_p(value.sourceline or 1, 1, f"A password in {etree.QName(el).localname}: base64 there is not encryption. Use a placeholder filled from the vault."))
    return out


# ---------- Kickstart

KS_COMMANDS = {
    "authselect", "autopart", "bootloader", "btrfs", "cdrom", "clearpart", "cmdline", "eula", "fcoe", "firewall", "firstboot", "graphical", "group",
    "halt", "harddrive", "ignoredisk", "iscsi", "iscsiname", "keyboard", "lang", "liveimg", "logging", "logvol", "mediacheck", "module", "mount",
    "network", "nfs", "ostreecontainer", "ostreesetup", "part", "partition", "poweroff", "raid", "realm", "reboot", "repo", "reqpart", "rescue", "rhsm",
    "rootpw", "selinux", "services", "shutdown", "skipx", "snapshot", "sshkey", "sshpw", "syspurpose", "text", "timesource", "timezone", "url", "user",
    "vnc", "volgroup", "xconfig", "zerombr", "zfcp", "zipl", "bootc", "nvdimm", "updates", "driverdisk", "install", "auth", "authconfig", "device",
}
KS_SECTIONS = {"%packages", "%pre", "%post", "%pre-install", "%onerror", "%traceback", "%addon", "%anaconda", "%certificate"}
KS_ONCE = {"lang", "keyboard", "timezone", "rootpw", "bootloader", "selinux", "firewall", "autopart", "clearpart", "zerombr", "url", "cdrom"}


def check_kickstart(text: str) -> list[dict]:
    """Sections closed by %end, known commands, no password in clear; then ksvalidator, when it is installed."""
    out, section, seen = [], None, {}
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        word = line.split()[0]
        if word.startswith("%"):
            if word == "%end":
                if section is None:
                    out.append(_p(n, 1, "%end with no section open."))
                section = None
            elif word in ("%include", "%ksappend"):
                pass
            elif word in KS_SECTIONS:
                if section:
                    out.append(_p(n, 1, f"{section[0]} (line {section[1]}) is not closed with %end before {word}."))
                section = (word, n)
            else:
                out.append(_p(n, 1, f"{word} is not a Kickstart section.", fix="Sections: " + ", ".join(sorted(KS_SECTIONS)) + "."))
            continue
        if section:
            continue
        if word not in KS_COMMANDS:
            near = difflib.get_close_matches(word, sorted(KS_COMMANDS), 1, 0.7)
            out.append(_p(n, 1, f"{word} is not a Kickstart command." + (f" Did you mean {near[0]}?" if near else ""), "warning"))
        if word in KS_ONCE:
            if word in seen:
                out.append(_p(n, 1, f"{word} is there twice (line {seen[word]} too): the last one wins.", "warning"))
            seen[word] = n
        args = line.split()[1:]
        if word in ("rootpw", "sshpw") and "--lock" not in args and "--iscrypted" not in args:
            value = next((a for a in args if not a.startswith("--")), "")
            if value and not PLACEHOLDER.match(value):
                out.append(_p(n, raw.find(value) + 1, f"A password in clear for {word}. Use --iscrypted with a hash, --lock and an SSH key, or a placeholder filled from the vault."))
        if word == "user":
            pw = next((a.split("=", 1)[1] for a in args if a.startswith("--password=")), "")
            if pw and "--iscrypted" not in args and not PLACEHOLDER.match(pw):
                out.append(_p(n, raw.find(pw) + 1, "A password in clear for user. Use --iscrypted with a hash, or an SSH key (sshkey)."))
    if section:
        out.append(_p(section[1], 1, f"{section[0]} is not closed with %end."))
    ks = _tool("ksvalidator")
    if ks and not [p for p in out if p["level"] == "error"]:
        with tempfile.NamedTemporaryFile("w", suffix=".ks", delete=False) as f:
            f.write(text)
        try:
            r = _run([ks, f.name], "")
            if r is not None and r.returncode != 0:
                for m in re.finditer(r"line (\d+): (.*)", r.stdout + r.stderr):
                    out.append(_p(int(m.group(1)), 1, m.group(2).strip()))
        finally:
            os.unlink(f.name)
    return out


# ---------- all

def guess(text: str) -> str:
    """The kind of a text, from its first lines."""
    head = text.lstrip()[:400]
    first = head.split("\n", 1)[0].strip()
    if first.startswith("#cloud-config") or first.startswith("## template:"):
        return "cloud-init"
    if first.startswith("#!"):
        return "shell"
    if head.startswith("<"):
        return "unattend"
    if head.startswith(("{", "[")):
        return "json"
    if re.search(r"(?m)^(%packages|%post|%pre)\b", text) or re.search(r"(?m)^(rootpw|bootloader|autopart|clearpart|zerombr)\b", head):
        return "kickstart"
    return "yaml"


def check(kind: str, text: str) -> dict:
    """Check a pasted or uploaded text. ok: no error (warnings are fine). The secrets are checked whatever the kind."""
    if kind == "auto":
        kind = guess(text)
    if kind not in KINDS:
        return {"kind": kind, "ok": False, "problems": [_p(1, 1, "This kind of file is not checked here.")], "fixed": ""}
    if len(text) > MOST:
        return {"kind": kind, "ok": False, "problems": [_p(1, 1, f"Too long: {MOST // 1024} KB at most.")], "fixed": ""}
    fixed = ""
    if kind == "json":
        problems, fixed = check_json(text)
    elif kind == "yaml":
        problems, fixed, _, _ = check_yaml(text)
    elif kind == "cloud-init":
        problems, fixed = check_cloud_init(text)
    elif kind == "shell":
        problems = check_shell(text)
    elif kind == "unattend":
        problems = check_unattend(text)
    else:
        problems = check_kickstart(text)
    taken = {(p["line"], p["msg"]) for p in problems}
    problems += [p for p in secrets(text) if (p["line"], p["msg"]) not in taken]
    problems.sort(key=lambda p: (p["line"], p["col"]))
    return {"kind": kind, "ok": not any(p["level"] == "error" for p in problems), "problems": problems[:PROBLEMS], "more": max(0, len(problems) - PROBLEMS), "fixed": fixed}


def values(kind: str, text: str):
    """The values of a JSON or YAML text with no error, as JSON can carry them (dates become text)."""
    doc = json.loads(text) if kind == "json" else next(iter(yaml.load_all(text, Loader=yaml.SafeLoader)), None)
    return json.loads(json.dumps(doc, default=str))


def first_error(kind: str, text: str) -> str:
    """For the server's own checks: the first error in plain words, or ""."""
    r = check(kind, text)
    e = next((p for p in r["problems"] if p["level"] == "error"), None)
    return f"line {e['line']}, column {e['col']}: {e['msg']}" if e else ""
