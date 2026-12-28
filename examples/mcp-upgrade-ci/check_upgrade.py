#!/usr/bin/env python3
"""Check saved MCP observations offline. Exit 0 for match, 1 for review, or 2 for invalid evidence."""

import argparse
import json
from datetime import date
from pathlib import Path

from tool_set_digest import DigestError, contract, extras


FORMAT = "histor.mcp-upgrade-snapshot/v1"
FIELDS = ("protocolVersion", "toolSetDigest", "toolExtrasDigest")
SIZE_LIMIT = 16 * 1024 * 1024
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def unique_object(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("duplicate JSON member")
    return values


def reject_constant(_):
    raise ValueError("non-finite JSON number")


def snapshot(path):
    with path.open("rb") as source:
        raw = source.read(SIZE_LIMIT + 1)
    if len(raw) > SIZE_LIMIT:
        raise ValueError("snapshot exceeds 16 MiB")
    data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("complete") is not True:
        raise ValueError("expected a complete snapshot in the HISTOR upgrade fixture format")
    if "nextCursor" in data:
        raise ValueError("collect all tool pages before taking a snapshot")
    for key in ("subject", "release", "protocolVersion"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing {key}")
    if date.fromisoformat(data["protocolVersion"]).isoformat() != data["protocolVersion"]:
        raise ValueError("expected a negotiated MCP revision in YYYY-MM-DD format")
    tools = data.get("tools")
    if not isinstance(tools, list):
        raise ValueError("expected a tools array")
    names = set()
    for tool in tools:
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str) or not tool["name"]:
            raise ValueError("expected a tool object with a name")
        if tool["name"] in names:
            raise ValueError("repeated tool name")
        names.add(tool["name"])
        if not isinstance(tool.get("inputSchema"), dict):
            raise ValueError("expected a tool inputSchema object")
    return {"subject": data["subject"], "release": data["release"],
            "protocolVersion": data["protocolVersion"], "toolCount": len(tools),
            "toolSetDigest": contract(tools)[0], "toolExtrasDigest": extras(tools)[0]}


def differences(before, after):
    return {field: {"before": before[field], "after": after[field]}
            for field in FIELDS if before[field] != after[field]}


def compare(baseline, repeat, candidate):
    if len({item["subject"] for item in (baseline, repeat, candidate)}) != 1:
        raise ValueError("snapshots describe different subjects")
    if baseline["release"] != repeat["release"]:
        raise ValueError("both baseline observations must describe the same release")
    control_changes = differences(baseline, repeat)
    if control_changes:
        return 2, {"status": "unstable_baseline", "baseline": baseline,
                   "repeat": repeat, "changes": control_changes}
    changes = differences(baseline, candidate)
    status = "review_required" if changes else "match"
    return int(bool(changes)), {"status": status, "baseline": baseline,
                                "candidate": candidate, "changes": changes}


def demo():
    baseline, repeat, candidate = [snapshot(FIXTURES / name)
                                    for name in ("old-1.json", "old-2.json", "new.json")]
    control_code, control = compare(baseline, repeat, repeat)
    release_code, release = compare(baseline, repeat, candidate)
    expected = {"protocolVersion": {"before": "2024-11-05", "after": "2026-07-28"}}
    verified = (control_code == 0 and release_code == 1 and release["changes"] == expected
                and baseline["toolCount"] == candidate["toolCount"] == 21)
    return int(not verified), {"demo_passed": verified,
                                "old_vs_old": {"exit": control_code, **control},
                                "old_vs_new": {"exit": release_code, **release}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="check the expected pass and review outcomes on the bundled captures")
    run = commands.add_parser("compare", help="compare one candidate with two captures of the reviewed release")
    run.add_argument("baseline", type=Path)
    run.add_argument("repeat", type=Path)
    run.add_argument("candidate", type=Path)
    args = cli.parse_args()
    try:
        if args.command == "demo":
            status, report = demo()
        else:
            status, report = compare(snapshot(args.baseline), snapshot(args.repeat), snapshot(args.candidate))
    except (DigestError, OSError, ValueError, RecursionError, OverflowError) as error:
        status, report = 2, {"status": "invalid_input", "detail": str(error)}
    print(json.dumps(report, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
