#!/usr/bin/env python3
"""Verify and load the HISTOR mini snapshot from its extracted directory."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

TABLES = ("servers", "changes", "toolsets")


def checked_file(directory, name, metadata):
    content = (directory / name).read_bytes()
    if len(content) != metadata["bytes"] or hashlib.sha256(content).hexdigest() != metadata["sha256"]:
        raise ValueError(f"{name} does not match the manifest")
    return content


def load_snapshot(directory):
    """Return original server and change rows and decoded tool lists keyed by digest."""
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    if manifest["type"] != "histor.mini-snapshot/v1":
        raise ValueError("unsupported mini snapshot format")
    files = manifest["files"]
    checked_file(directory, "source-manifest.json", files["source-manifest.json"])
    records = {}
    for table in TABLES:
        name = f"{table}.jsonl"
        lines = checked_file(directory, name, files[name]).splitlines()
        if len(lines) != files[name]["rows"]:
            raise ValueError(f"{name} row count does not match the manifest")
        records[table] = [json.loads(line) for line in lines]

    servers = {row["id"]: row for row in records["servers"]}
    if len(servers) != len(records["servers"]) or set(servers) != set(manifest["serverIds"]):
        raise ValueError("server IDs do not match the manifest")
    tools = {}
    for row in records["toolsets"]:
        digest = row["digest"]
        definitions = json.loads(row["toolsJson"])
        if digest in tools or not isinstance(definitions, list):
            raise ValueError(f"invalid or repeated tool set {digest}")
        tools[digest] = definitions
    referenced = {row["toolSetDigest"] for row in servers.values()}
    for row in servers.values():
        if len(tools[row["toolSetDigest"]]) != row["toolCount"]:
            raise ValueError(f"tool count differs for {row['id']}")
    change_ids = set()
    for change in records["changes"]:
        if change["serverId"] not in servers or change["id"] in change_ids:
            raise ValueError("change references an unknown server or repeats a change ID")
        change_ids.add(change["id"])
        referenced.update((change["fromToolSetDigest"], change["toToolSetDigest"]))
    if referenced != set(tools):
        raise ValueError("tool-set rows do not match the referenced digests")
    return {"manifest": manifest, "servers": servers, "changes": records["changes"], "toolsets": tools}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    args = cli.parse_args(argv)
    try:
        snapshot = load_snapshot(args.directory)
        print(json.dumps({
            "sourceRevision": snapshot["manifest"]["source"]["revision"],
            "servers": len(snapshot["servers"]),
            "changes": len(snapshot["changes"]),
            "toolsets": len(snapshot["toolsets"]),
            "toolsAcrossToolsets": sum(len(tools) for tools in snapshot["toolsets"].values()),
            "changeIds": [change["id"] for change in snapshot["changes"]],
        }, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Invalid HISTOR mini snapshot: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
