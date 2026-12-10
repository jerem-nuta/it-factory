"""Rules for names, IP addresses and subnets. The same rules run in the browser; these ones decide."""

import ipaddress
import re

LABEL = r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?"
NAME = re.compile(rf"{LABEL}(\.{LABEL})*", re.I)
RANGE_NAMES = {"reserved": "Reserved", "dhcp": "DHCP", "ipam": "IPAM"}


class Refused(Exception):
    """Something the person asked for is not allowed. The message is shown to them."""


def is_v4(x: str) -> bool:
    try:
        return str(ipaddress.IPv4Address(x)) == x
    except ValueError:
        return False


def is_ip(x: str) -> bool:
    try:
        ipaddress.ip_address(x)
        return True
    except ValueError:
        return False


def is_name(x: str) -> bool:
    return len(x) < 254 and bool(NAME.fullmatch(x)) and not re.fullmatch(r"[0-9.]+", x)


def is_fqdn(x: str) -> bool:
    return is_name(x) and bool(re.search(r"\..*[a-z]", x, re.I))


def num(ip: str) -> int:
    return int(ipaddress.IPv4Address(ip))


def cidr(text: str) -> ipaddress.IPv4Network:
    """Read 192.168.10.0/24. Raises Refused with a helpful message."""
    m = re.fullmatch(r"(\d+\.\d+\.\d+\.\d+)/(\d{1,2})", text.strip())
    if not m or not is_v4(m[1]) or not 16 <= int(m[2]) <= 30:
        raise Refused("Enter a CIDR from /16 to /30, such as 192.168.10.0/24.")
    net = ipaddress.IPv4Network(text.strip(), strict=False)
    if str(net.network_address) != m[1]:
        raise Refused(f"This subnet starts at {net}.")
    return net


def check_ranges(net: ipaddress.IPv4Network, ranges: list[dict], elements: list[str]) -> None:
    lo, hi = int(net.network_address), int(net.broadcast_address)
    seen: list[tuple[int, int, str]] = []
    for r in ranges:
        label = RANGE_NAMES[r["type"]]
        if not is_v4(r["from"]) or not is_v4(r["to"]):
            raise Refused(f"The {label} range needs two IP addresses.")
        a, b = num(r["from"]), num(r["to"])
        if a > b:
            raise Refused(f"In the {label} range, the first address must come before the last.")
        if a < lo or b > hi:
            raise Refused(f"The {label} range is not inside {net}.")
        for c, d, other in seen:
            if a <= d and b >= c:
                raise Refused(f"The {label} range overlaps the {other} range.")
        if r["type"] == "ipam" and r.get("el") not in elements:
            raise Refused("Choose the cluster of each IPAM range among those under “Used on”.")
        seen.append((a, b, label))


def status(subnet, ip: str, records: dict) -> str:
    """What an address is: free, taken, reserved, dhcp, ipam, gateway or system."""
    n = num(ip)
    if n in (subnet.lo, subnet.hi):
        return "system"
    if ip in records:
        return "taken"
    if subnet.gw and ip == subnet.gw:
        return "gateway"
    for r in subnet.ranges:
        if num(r["from"]) <= n <= num(r["to"]):
            return r["type"]
    return "free"


def right_on(subnet, person: str, role: str, groups: list[str]) -> str | None:
    """What this person may do on this subnet: manage, take, or None when it is hidden from them."""
    if role == "Admin":
        return "manage"
    if subnet.who == "all":
        return "take"
    if subnet.who == "user":
        return subnet.right if subnet.person == person else None
    return subnet.right if any(g in groups for g in subnet.groups) else None
