#!/usr/bin/env python3
"""Build the December 21 HISTOR mini snapshot from a local verified source export."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from sample_snapshot import DIGEST_RE, HashingReader, drain_and_verify

REVISION = "1b7f6e4e46f1df2c138c4bc4059440ac80d79561"
SOURCE_SHA256 = "c53ce844d65a3415110e9902bd06ebd7f8b71041e5ccc73cb58f35cf8e7aa86c"
DATE = "2026-12-21"
REPO = "alexar76/histor-mcp-tool-definitions"
COHORT = {
    "3b8d08fc23772c3f": "dev.modelmarket/esim",
    "4742bb2aae7321ba": "dev.modelmarket/symmartys",
    "7ae3dcf9233c5105": "dev.modelmarket/weather",
    "e1eb27d49e525f9f": "dev.modelmarket/domains",
}
HISTOR = Path(__file__).resolve().parents[1]


def checked_rows(source, name, manifest):
    with (source / name).open("rb") as stream:
        reader = HashingReader(stream)
        with gzip.GzipFile(fileobj=reader) as uncompressed:
            yield from uncompressed
        drain_and_verify(name, reader, manifest["files"][name])


def select(source, manifest):
    servers = {}
    latest = set()
    for line in checked_rows(source, "servers.jsonl.gz", manifest):
        row = json.loads(line)
        key = row["id"]
        if key in COHORT:
            if row["name"] != COHORT[key] or key in servers:
                raise ValueError(f"unexpected server record {key}")
            servers[key] = line
            latest.add(row["toolSetDigest"])
    if set(servers) != set(COHORT):
        raise ValueError("the source export does not contain the full cohort")

    changes = {}
    needed = set(latest)
    for line in checked_rows(source, "changes.jsonl.gz", manifest):
        row = json.loads(line)
        if row["serverId"] in servers:
            changes[row["id"]] = line
            needed.update((row["fromToolSetDigest"], row["toToolSetDigest"]))

    toolsets = {}
    for line in checked_rows(source, "toolsets.jsonl.gz", manifest):
        match = DIGEST_RE.match(line.lstrip(b"{ \t"))
        digest = match.group(1).decode("ascii") if match else json.loads(line)["digest"]
        if digest in needed:
            if digest in toolsets:
                raise ValueError(f"repeated tool set {digest}")
            toolsets[digest] = line
    if needed != set(toolsets):
        raise ValueError("the source export does not contain all referenced tool sets")
    return {"servers": servers, "changes": changes, "toolsets": toolsets}


def file_metadata(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="directory with the pinned upstream manifest and three gzip tables")
    cli.add_argument("output", type=Path, help="output ZIP path")
    args = cli.parse_args()
    source_manifest = (args.source / "manifest.json").read_bytes()
    if file_metadata(source_manifest)["sha256"] != SOURCE_SHA256:
        cli.error("source manifest must match the pinned Hugging Face revision")
    original = json.loads(source_manifest)
    tables = select(args.source, original)
    files = {"source-manifest.json": source_manifest}
    metadata = {"source-manifest.json": file_metadata(source_manifest)}
    for table, rows in tables.items():
        name = table + ".jsonl"
        content = b"".join(rows[key] for key in sorted(rows))
        files[name] = content
        metadata[name] = {"rows": len(rows), **file_metadata(content)}
    manifest = {
        "type": "histor.mini-snapshot/v1",
        "source": {
            "date": DATE,
            "dataset": REPO,
            "revision": REVISION,
            "url": f"https://huggingface.co/datasets/{REPO}/tree/{REVISION}",
            "treeSize": original["treeHead"]["treeSize"],
            "originalFiles": {name: original["files"][name] for name in (
                "servers.jsonl.gz", "changes.jsonl.gz", "toolsets.jsonl.gz"
            )},
        },
        "license": original["license"],
        "serverIds": sorted(COHORT),
        "selection": "Four ModelMarket remote servers by fixed ID, every change for those IDs, and all referenced tool sets.",
        "files": metadata,
    }
    files["manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    for name in ("README.md", "load.py"):
        files[name] = (HISTOR / "examples" / "mini-snapshot" / name).read_bytes()
    files["LICENSE-code.txt"] = (HISTOR / "LICENSE").read_bytes()
    with ZipFile(args.output, "w") as archive:
        for name, content in sorted(files.items()):
            entry = ZipInfo(f"histor-mini-snapshot-{DATE}/{name}", (2026, 12, 21, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content)


if __name__ == "__main__":
    main()
