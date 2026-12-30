#!/usr/bin/env python3
"""Does a published MCP server still serve the tool list it had on its release day?

An install resolves a server's SDK and schema libraries anew each time, so the same package version can serve another
tool list months later. `capture` starts the server once over stdio and saves what it lists; `compare` checks a fresh
capture against two captures made at the release. Exit 0: the same list. 1: it changed. 2: the two release captures
disagree, or the input cannot be used. Python 3.9 or later, standard library only; nothing is sent anywhere.
"""

import argparse
import json
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

FORMAT = "histor.mcp-upgrade-snapshot/v1"
PROTOCOL = "2025-06-18"
SIZE_LIMIT = 16 * 1024 * 1024
MAX_PAGES = 200
MAX_SHOWN = 12
# The libraries that write tool definitions for a server: the SDK or framework and what turns its types into a schema.
LIBRARIES = {"npm": ("@modelcontextprotocol/sdk", "@modelcontextprotocol/server", "@modelcontextprotocol/core", "fastmcp",
                     "zod", "zod-to-json-schema"),
             "pypi": ("mcp", "mcp-types", "fastmcp", "fastmcp-slim", "pydantic", "pydantic-core")}
VERSION = re.compile(r"^[0-9A-Za-z][0-9A-Za-z.+_-]{0,63}$")


class Unusable(Exception):
    """The capture or the input cannot be used; the message says why."""


# -- capture -------------------------------------------------------------------------------------------------------

class Server:
    """One MCP server on stdio: a line of JSON out, lines of JSON back, until the deadline."""

    def __init__(self, command, seconds):
        self.deadline = time.monotonic() + seconds
        try:
            self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError as error:
            raise Unusable(f"cannot start {command[0]}: {error}") from error
        self.lines = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for raw in self.proc.stdout:
            self.lines.put(raw)
        self.lines.put(None)

    def ask(self, rid, method, params=None):
        self.tell({"jsonrpc": "2.0", "id": rid, "method": method, **({"params": params} if params is not None else {})})
        while True:
            left = self.deadline - time.monotonic()
            if left <= 0:
                raise Unusable(f"no answer to {method} in time")
            try:
                raw = self.lines.get(timeout=left)
            except queue.Empty:
                raise Unusable(f"no answer to {method} in time") from None
            if raw is None:
                raise Unusable(f"the server exited before it answered {method}")
            if len(raw) > SIZE_LIMIT:
                raise Unusable("an answer is larger than 16 MiB")
            try:
                message = json.loads(raw)
            except ValueError:
                continue              # a log line on stdout: not ours to judge here
            if isinstance(message, dict) and message.get("id") == rid and ("result" in message or "error" in message):
                if "error" in message:
                    raise Unusable(f"{method} was refused: {json.dumps(message['error'])[:300]}")
                if not isinstance(message["result"], dict):
                    raise Unusable(f"{method} answered without an object")
                return message["result"]

    def tell(self, message):
        try:
            self.proc.stdin.write((json.dumps(message) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except OSError as error:
            raise Unusable(f"the server closed its input: {error}") from error

    def close(self):
        for stream in (self.proc.stdin, self.proc.stdout):
            try:
                stream.close()
            except OSError:
                pass
        try:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()


def installed(site):
    """Resolved versions of the listed libraries under an npm prefix (with node_modules) or a Python site folder."""
    site = Path(site)
    found = {}
    lock = site / "node_modules" / ".package-lock.json"
    if lock.is_file():
        try:
            packages = json.loads(lock.read_text(encoding="utf-8")).get("packages") or {}
        except (OSError, ValueError, AttributeError):
            packages = {}
        for name in LIBRARIES["npm"]:
            version = (packages.get(f"node_modules/{name}") or {}).get("version") if isinstance(packages, dict) else None
            if isinstance(version, str) and VERSION.match(version):
                found[name] = version
    for info in site.glob("*.dist-info"):
        dist, dash, version = info.name[: -len(".dist-info")].rpartition("-")
        name = re.sub(r"[-_.]+", "-", dist).lower()
        if dash and name in LIBRARIES["pypi"] and VERSION.match(version):
            found[name] = version
    return dict(sorted(found.items()))


def capture(command, subject, release, seconds=60, site=None):
    server = Server(command, seconds)
    try:
        hello = server.ask(1, "initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                             "clientInfo": {"name": "same-version-check", "version": "1"}})
        server.tell({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools, cursor = [], None
        for page in range(MAX_PAGES):
            listed = server.ask(2 + page, "tools/list", {"cursor": cursor} if cursor else {})
            if not isinstance(listed.get("tools"), list):
                raise Unusable("tools/list answered without a tools array")
            tools += listed["tools"]
            cursor = listed.get("nextCursor")
            if not cursor:
                break
        else:
            raise Unusable(f"the tool list did not end in {MAX_PAGES} pages")
    finally:
        server.close()
    shot = {"format": FORMAT, "complete": True, "subject": subject, "release": release,
            "protocolVersion": hello.get("protocolVersion"), "serverInfo": hello.get("serverInfo"), "tools": tools,
            "capturedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if site:
        shot["libraries"] = installed(site)
    check(shot)
    return shot


# -- compare -------------------------------------------------------------------------------------------------------

def check(shot):
    if not isinstance(shot, dict) or shot.get("format") != FORMAT or shot.get("complete") is not True:
        raise Unusable("expected a complete snapshot in the format " + FORMAT)
    for key in ("subject", "release", "protocolVersion"):
        if not isinstance(shot.get(key), str) or not shot[key].strip():
            raise Unusable(f"the snapshot has no {key}")
    names = set()
    if not isinstance(shot.get("tools"), list):
        raise Unusable("the snapshot has no tools array")
    for tool in shot["tools"]:
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str) or not tool["name"]:
            raise Unusable("a tool has no name")
        if tool["name"] in names:
            raise Unusable(f"the tool name {tool['name']!r} is listed twice")
        names.add(tool["name"])
    return shot


def load(path):
    try:
        raw = Path(path).read_bytes()
    except OSError as error:
        raise Unusable(f"cannot read {path}: {error}") from error
    if len(raw) > SIZE_LIMIT:
        raise Unusable(f"{path} is larger than 16 MiB")
    try:
        return check(json.loads(raw))
    except ValueError as error:
        raise Unusable(f"{path} is not JSON: {error}") from error


def paths(before, after, at=""):
    """Every place where two JSON values differ, as dotted paths."""
    if isinstance(before, dict) and isinstance(after, dict):
        out = []
        for key in sorted(set(before) | set(after)):
            here = f"{at}.{key}" if at else key
            if key not in before:
                out.append(f"{here}: added")
            elif key not in after:
                out.append(f"{here}: removed")
            else:
                out += paths(before[key], after[key], here)
        return out
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        return [p for i in range(len(before)) for p in paths(before[i], after[i], f"{at}[{i}]")]
    return [] if before == after and type(before) is type(after) else [f"{at}: changed"]


def differences(before, after):
    old, new = ({tool["name"]: tool for tool in shot["tools"]} for shot in (before, after))
    out = {"added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new)), "changed": {}}
    for name in sorted(set(old) & set(new)):
        found = paths(old[name], new[name])
        if found:
            out["changed"][name] = found[:MAX_SHOWN] + ([f"… {len(found) - MAX_SHOWN} more"] if len(found) > MAX_SHOWN else [])
    if before["protocolVersion"] != after["protocolVersion"]:
        out["protocolVersion"] = {"before": before["protocolVersion"], "after": after["protocolVersion"]}
    return out if any(out.values()) else {}


def moved(before, after):
    """Libraries the two installs resolved differently, or None when a snapshot does not say."""
    old, new = before.get("libraries"), after.get("libraries")
    if not isinstance(old, dict) or not isinstance(new, dict):
        return None
    return [{"name": name, "from": old.get(name), "to": new.get(name)}
            for name in sorted(set(old) | set(new)) if old.get(name) != new.get(name)]


def compare(first, second, today):
    if len({shot["subject"] for shot in (first, second, today)}) != 1:
        raise Unusable("the snapshots describe different subjects")
    if len({shot["release"] for shot in (first, second, today)}) != 1:
        raise Unusable("the snapshots describe different releases: this check is for one version on two days")
    noise = differences(first, second)
    if noise:
        return 2, {"status": "unstable_release_captures", "changes": noise,
                   "note": "the two captures of the release day disagree, so a difference today would prove nothing"}
    changes = differences(first, today)
    report = {"status": "changed" if changes else "same", "subject": today["subject"], "release": today["release"],
              "tools": {"release": len(first["tools"]), "today": len(today["tools"])}, "changes": changes}
    libraries = moved(first, today)
    if libraries is not None:
        report["librariesMoved"] = libraries
    return int(bool(changes)), report


# -- command line --------------------------------------------------------------------------------------------------

def demo():
    here = Path(__file__).resolve().parent / "fixtures"
    first, second, today = (load(here / name) for name in ("release-1.json", "release-2.json", "today.json"))
    same_code, same = compare(first, second, second)
    code, report = compare(first, second, today)
    ok = (same_code == 0 and code == 1 and set(report["changes"]["changed"]) == {"find_notes", "read_note"}
          and [m["name"] for m in report["librariesMoved"]] == ["fastmcp", "mcp", "pydantic"])
    return int(not ok), {"demo_passed": ok, "release_day_twice": {"exit": same_code, **same}, "release_day_and_today": {"exit": code, **report}}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="run the bundled example: the same list twice, then a changed one")
    take = commands.add_parser("capture", help="start the server and save the tool list it serves")
    take.add_argument("--subject", required=True, help="what is captured, for example pypi:my-mcp")
    take.add_argument("--release", required=True, help="the package version that is installed")
    take.add_argument("--out", required=True, type=Path)
    take.add_argument("--site", help="where it is installed (an npm prefix or a Python site folder), to record its SDK versions")
    take.add_argument("--seconds", type=int, default=60)
    take.add_argument("server", nargs=argparse.REMAINDER, help="after --, the command that starts the server on stdio")
    run = commands.add_parser("compare", help="two captures of the release day, then today's")
    for name in ("first", "second", "today"):
        run.add_argument(name, type=Path)
    args = cli.parse_args(argv)
    try:
        if args.command == "demo":
            status, report = demo()
        elif args.command == "capture":
            command = args.server[1:] if args.server[:1] == ["--"] else args.server
            if not command:
                raise Unusable("give the command that starts the server after --")
            shot = capture(command, args.subject, args.release, args.seconds, args.site)
            args.out.write_text(json.dumps(shot, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            status, report = 0, {"status": "captured", "out": str(args.out), "tools": len(shot["tools"]),
                                 "protocolVersion": shot["protocolVersion"], **({"libraries": shot["libraries"]} if "libraries" in shot else {})}
        else:
            status, report = compare(load(args.first), load(args.second), load(args.today))
    except Unusable as error:
        status, report = 2, {"status": "unusable", "detail": str(error)}
    print(json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
