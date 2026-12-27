#!/usr/bin/env python3
"""Maintain the egress policy for the one Docker bridge used to fetch packages."""

import fcntl
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

STATE = Path("/run/histor-firewall")
MARKER = STATE / "fetch.json"
TABLE = ("inet", "histor_fetch")
POLICY_VERSION = 1
NONPUBLIC_V4 = (
    "0.0.0.0/8, 10.0.0.0/8, 100.64.0.0/10, 127.0.0.0/8, 169.254.0.0/16, 172.16.0.0/12, "
    "192.0.0.0/24, 192.0.2.0/24, 192.88.99.0/24, 192.168.0.0/16, 198.18.0.0/15, "
    "198.51.100.0/24, 203.0.113.0/24, 224.0.0.0/4, 240.0.0.0/4"
)


def command(*args):
    return subprocess.check_output(args, text=True, timeout=15)


def checked_interface(name):
    if not name or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,15}", name):
        raise ValueError("unsafe or missing interface name")
    return name


def network_details():
    (network,) = json.loads(command("docker", "network", "inspect", "histor-fetch"))
    options = network["Options"]
    if (network["Driver"] != "bridge" or network["Internal"] or network["EnableIPv6"]
            or options.get("com.docker.network.bridge.enable_icc") != "false"):
        raise ValueError("histor-fetch must be an IPv4 bridge with inter-container traffic disabled")
    ident = network["Id"]
    if not re.fullmatch(r"[0-9a-f]{64}", ident):
        raise ValueError("missing Docker network ID")
    bridge = checked_interface(options.get("com.docker.network.bridge.name", f"br-{ident[:12]}"))
    routes = json.loads(command("ip", "-j", "-4", "route", "show", "default"))
    uplinks = sorted({checked_interface(route["dev"]) for route in routes})
    if not uplinks or any(dev == bridge or dev.startswith(("br-", "docker", "lo")) for dev in uplinks):
        raise ValueError("no independent IPv4 uplink")
    return ident, bridge, uplinks


def rules(bridge, uplinks):
    allowed_interfaces = ", ".join(json.dumps(dev) for dev in uplinks)
    return f'''
table inet histor_fetch {{
    set nonpublic {{
        type ipv4_addr
        flags interval
        elements = {{ {NONPUBLIC_V4} }}
    }}
    chain input {{
        type filter hook input priority -10; policy accept;
        iifname "{bridge}" counter drop
    }}
    chain forward {{
        type filter hook forward priority -10; policy accept;
        iifname "{bridge}" jump fetch_egress
    }}
    chain fetch_egress {{
        meta nfproto != ipv4 counter drop
        ct status dnat counter drop
        oifname != {{ {allowed_interfaces} }} counter drop
        ip daddr @nonpublic counter drop
        ip daddr {{ 1.1.1.1, 9.9.9.9 }} meta l4proto {{ tcp, udp }} th dport 53 return
        tcp dport {{ 80, 443 }} return
        counter drop
    }}
}}
'''


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def live_table():
    result = subprocess.run(("nft", "-sn", "list", "table", *TABLE), capture_output=True, text=True, timeout=15)
    if result.returncode and "No such file or directory" not in result.stderr:
        raise RuntimeError(result.stderr.strip())
    return result.stdout if result.returncode == 0 else ""


def apply():
    ident, bridge, uplinks = network_details()
    policy = rules(bridge, uplinks)
    active = live_table()
    try:
        previous = json.loads(MARKER.read_text())
    except (OSError, ValueError):
        previous = {}
    state = {"policyVersion": POLICY_VERSION, "networkId": ident, "bridge": bridge, "rulesHash": digest(policy)}
    if not active or any(previous.get(k) != v for k, v in {**state, "tableHash": digest(active)}.items()):
        batch = ("delete table inet histor_fetch\n" if active else "") + policy
        for flags in (("-c",), ()):
            subprocess.run(("nft", *flags, "-f", "-"), input=batch, text=True, check=True, timeout=15)
        active = live_table()
        if not active:
            raise RuntimeError("could not read back the fetch firewall")
    state.update(tableHash=digest(active), verifiedAt=time.time())
    temporary = MARKER.with_suffix(".tmp")
    temporary.write_text(json.dumps(state) + "\n")
    temporary.chmod(0o644)
    temporary.replace(MARKER)


def main():
    if os.getuid() != 0:
        raise SystemExit("histor-fetch-firewall must run as root")
    STATE.mkdir(mode=0o755, exist_ok=True)
    with (STATE / "fetch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            apply()
        except Exception:
            MARKER.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    main()
