#!/usr/bin/env python3
"""Build the reproducible public Google Ads CI example from the Version Lab archive."""

import argparse
import hashlib
import json
import lzma
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
MTL = REPO / "mcp-tool-set-digest"
RUN = REPO / "artifacts/version-lab-2026-12-27"
DESTINATION = HERE.parents[1] / "docs/landing/assets/mcp-upgrade-ci-google-ads-v1.zip"
SUBJECT = "npm:mcp-google-ads"
CAPTURES = {("3.1.2", 1): "old-1.json", ("3.1.2", 2): "old-2.json", ("4.0.0", 1): "new.json"}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def collect(archive):
    captures = {}
    with lzma.open(archive, "rt", encoding="utf-8") as source:
        for row in map(json.loads, source):
            if f"{row['registry']}:{row['name']}" != SUBJECT:
                continue
            key = row["version"], row["take"]
            if key not in CAPTURES or key in captures or row["report"]["status"] != "ok":
                raise ValueError("unexpected Google Ads observation")
            captures[key] = row
    if captures.keys() != CAPTURES.keys():
        raise ValueError("Google Ads triplet is incomplete")
    return captures


def build(archive, output):
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    expected_checksum = (RUN / "SHA256SUMS").read_text().split()[0]
    if checksum != expected_checksum:
        raise ValueError("source archive does not match the recorded checksum")
    captures = collect(archive)
    if len({(row["worker"], row["report"]["image"]) for row in captures.values()}) != 1:
        raise ValueError("Google Ads observations came from different workers or runtime images")
    files = {
        "README.md": (HERE / "README.md").read_bytes(),
        "check_upgrade.py": (HERE / "check_upgrade.py").read_bytes(),
        "tool_set_digest.py": (MTL / "implementations/python/tool_set_digest.py").read_bytes(),
        "LICENSE-HISTOR": (HERE.parents[1] / "LICENSE").read_bytes(),
        "LICENSE-MTL": (MTL / "LICENSE-MIT").read_bytes(),
        "LICENSE-mcp-google-ads": (HERE / "LICENSE-mcp-google-ads").read_bytes(),
    }
    for key, name in CAPTURES.items():
        row = captures[key]
        report = row["report"]
        tools = report["tools"]
        if len(tools) != 21 or any(set(tool) != {"name", "description", "inputSchema"} for tool in tools):
            raise ValueError("Google Ads captures differ from the audited public tool shape")
        files[f"fixtures/{name}"] = json_bytes({
            "format": "histor.mcp-upgrade-snapshot/v1", "complete": True, "subject": SUBJECT,
            "release": row["version"], "protocolVersion": report["protocolVersion"], "tools": tools,
            "evidence": {"observedAt": row["at"], "take": row["take"], "archiveSha256": checksum},
        })
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                                for name, data in sorted(files.items())).encode("utf-8")
    with ZipFile(output, "w") as archive_zip:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"mcp-upgrade-ci-google-ads/{name}", (2026, 12, 27, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive_zip.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, default=RUN / "results.jsonl.xz")
    cli.add_argument("--output", type=Path, default=DESTINATION)
    args = cli.parse_args()
    build(args.archive, args.output)
    print(args.output)


if __name__ == "__main__":
    main()
