"""2.5d: the operating system of a VM in two tags, its family and its version.

Jerem, 18 December 19:56: "On the scan if vm have vmware tools or nutanix guest tools you can automatically tag them with their os type family
Microsoft or Linux for example and eventualy the version Windows 11, Windows 2022, RedHat 6, Red Hat 8, rocky linux etc ...".

Each source writes it its own way:
    Nutanix Guest Tools       windows:64:WindowsServer2008R2Standard, linux:64:Rocky Linux-9.4
    VMware Tools              Red Hat Enterprise Linux 8 (64-bit), Microsoft Windows Server 2022 (64-bit)
    the system of a VM,       RHEL_8_64, WINDOWS_9_SERVER_64 (which is Windows Server 2016), windows2019srvNext_64Guest (2022)
    as chosen in vCenter
of() gives the same two words for all of them: ("Microsoft", "Windows 2022"), ("Linux", "Red Hat 8"). Nothing is guessed: what names no
system gives no tag, and a Linux that does not say which gives its family only.
"""

import re

MICROSOFT, LINUX = "Microsoft", "Linux"
MAIN = "Operating systems"  # the main name of these tags in Administration, Categories
# the names VMware gave before the product had its own: https://knowledge.broadcom.com/external/article/321876
EARLY = {"windows2022srvnext": "Windows 2025", "windows2019srvnext": "Windows 2022", "windowsserver2021": "Windows 2022", "windows9server": "Windows 2016", "windows9srv": "Windows 2016",
         "windows8server": "Windows 2012", "windows8srv": "Windows 2012", "windows7server": "Windows 2008 R2", "windows7srv": "Windows 2008 R2", "winlonghorn": "Windows 2008",
         "winnet": "Windows 2003", "windows9": "Windows 10", "winxp": "Windows XP", "winvista": "Windows Vista"}
SERVERS = re.compile(r"(2003|2008|2012|2016|2019|2022|2025)(r2)?")
CLIENTS = re.compile(r"windows(?:client)?(xp|vista|7|8\.1|81|8|10|11|12)(?!\d)")
# the distributions, the more precise words first: Oracle Linux also says "Red Hat" in some answers
DISTROS = [("Rocky Linux", r"rocky"), ("AlmaLinux", r"alma"), ("Oracle Linux", r"oracle|\bol\b"), ("CentOS", r"centos"), ("Red Hat", r"red ?hat|rhel"), ("Ubuntu", r"ubuntu"),
           ("openSUSE", r"open ?suse"), ("SUSE", r"suse|sles"), ("Debian", r"debian"), ("Fedora", r"fedora"), ("Amazon Linux", r"amazon"), ("Photon OS", r"photon"),
           ("Flatcar", r"flatcar"), ("CoreOS", r"core ?os"), ("Alpine", r"alpine"), ("Arch Linux", r"arch linux"), ("Talos", r"talos"), ("Asianux", r"asianux")]
OTHERS = [("FreeBSD", r"free ?bsd"), ("Solaris", r"solaris"), ("macOS", r"darwin|mac ?os"), ("ESXi", r"vmkernel|vmware esxi?")]
NAMES = [d for d, _ in (*DISTROS, *OTHERS)]


def _version(text: str, after: int, both: bool) -> str:
    """The first number after the name of a distribution: 9 of "Rocky Linux-9.4"; with both, 22.04 of "Ubuntu 22.04.5"."""
    m = re.search(r"(\d{1,2})(?:\.(\d{1,2}))?", text[after:])
    return "" if not m else f"{m[1]}.{m[2]}" if both and m[2] else m[1]


def of(text: str, family: str = "") -> tuple[str, str]:
    """(family, version) of a system, from any of these ways to write it. family: what the source says it is, when it says it apart."""
    t = str(text or "").strip()
    m = re.match(r"(windows|linux):(?:32|64)?:", t, re.I)  # Nutanix Guest Tools
    if m:
        family, t = m[1], t[m.end():] or m[1]
    t = re.sub(r"\(?(?:32|64)[- ]?bit\)?|x86[_-]64|amd64|(?<=[a-z_])64(?=guest|_|$)|(?:_|\b)(?:32|64)(?=_|$)|guest$", " ", t, flags=re.I)  # 64 bits is no version
    low = re.sub(r"[_\-/:]+", " ", t.lower()).strip()
    tight = low.replace(" ", "")
    if tight.startswith("microsoft"):
        tight = tight[9:]
    if tight.startswith("win") or family.lower() in ("windows", "microsoft"):
        early = next((v for k, v in EARLY.items() if tight.startswith(k)), "")
        if early:
            return MICROSOFT, early
        s, c = SERVERS.search(tight), CLIENTS.search(tight)
        if s:
            return MICROSOFT, f"Windows {s[1]}{' R2' if s[2] else ''}"
        if c:
            return MICROSOFT, "Windows " + {"xp": "XP", "vista": "Vista", "81": "8.1"}.get(c[1], c[1])
        return MICROSOFT, ""
    for name, words in DISTROS:
        m = re.search(words, low)
        if m:
            v = _version(low, m.end(), name in ("Ubuntu", "Alpine", "openSUSE"))
            return LINUX, f"{name} {v}" if v else name
    for name, words in OTHERS:
        m = re.search(words, low)
        if m:
            v = _version(low, m.end(), False)
            return "", f"{name} {v}" if v and name != "macOS" else name
    return (LINUX, "") if "linux" in low or family.lower() == "linux" else ("", "")


def tags(text: str, family: str = "") -> list[str]:
    """The tags of a VM whose system is written so."""
    return [x for x in of(text, family) if x]


def kept(text: str, by: str, family: str = "") -> dict:
    """What a reading keeps of it on the line of the VM: the words of the source, who said it, and the tags. Nothing when nothing was said."""
    return {"os": text, "osby": by, "ost": tags(text, family)} if text or family else {}


def known(tag: str) -> bool:
    """One of the tags given here."""
    return tag in (MICROSOFT, LINUX) or bool(re.fullmatch(r"Windows (?:XP|Vista|[\d.]+)(?: R2)?", tag)) or any(re.fullmatch(re.escape(n) + r"(?: [\d.]+)?", tag) for n in NAMES)
