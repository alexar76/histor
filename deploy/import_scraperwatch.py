"""Compile the reviewed December release offline. No database or network access."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from datetime import date
from pathlib import Path

SOURCE = "ef09d22046ef6530285a4292ea9595975a25f1227751616caa8d2d858b16a74b"
FOCUS = "7dd017f3978bfa7796bd0a8d31afe3817ccbd607acb0e4ed9dc9cd0478db31d1"
TARGETS = "cf2c1b8d224f36c2b09f7fa9e20b22ef8a0f64cdca1d15babd70efa608333719"
IMPACT = {"Breaks existing callers": "breaking", "Breaks only some callers": "conditional",
          "Does not break callers": "non-breaking"}


def pinned(path: Path, digest: str) -> list[dict]:
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"unreviewed input: {path.name}")
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True))


def arguments(i: int, focus: dict) -> list[dict]:
    # The reviewed focus is a search predicate, not a reconstruction of every edit.
    arg = {k: focus[k] for k in ("argument", "operation", "fromType", "toType") if focus[k]}
    if 31 <= i <= 37:
        return [{**arg, "lostTypes": ["number", "null"], "toType": "integer", "minimum": 0, "maximum": 46}]
    if i == 39:
        return [{**arg, "argument": name, "fromType": "number", "toType": "integer",
                 "minimum": -100000, "maximum": 100000} for name in ("startYear", "endYear")]
    if i == 193:
        return [{"argument": name, "operation": "removed"} for name in ("contact_person", "phone", "email")] + [
            {"argument": "business_name", "operation": "optional"}]
    return [arg]


def compile_index(panel: Path, focus: Path, targets: Path) -> bytes:
    source = pinned(panel, SOURCE)
    predicates = pinned(focus, FOCUS)
    identities = pinned(targets, TARGETS)
    if len(source) != 257 or len({r["endpoint"] for r in source}) != 43:
        raise ValueError("unexpected panel")
    records = []
    for i, (row, key, target) in enumerate(zip(source, predicates, identities, strict=True), 1):
        if str(i) != key["row"] or str(i) != target["row"]:
            raise ValueError(f"misaligned row {i}")
        changes = arguments(i, key)
        if any(c["argument"] not in row["reason"] for c in changes):
            raise ValueError(f"review argument mapping at row {i}")
        records.append({
            "row": i, "day": date.fromisoformat(row["day"]).isoformat(),
            # Never transfer evidence to another address found by a follow-up query.
            "targetId": target["original_id"],
            "endpointSha256": hashlib.sha256(row["endpoint"].encode()).hexdigest(),
            "tool": row["tool"], "field": "inputSchema", "assessment": IMPACT[row["result"]],
            "arguments": changes,
        })
    payload = {"schema": "histor.external-evidence/v1", "sourceSha256": SOURCE, "records": records}
    return (json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "focus", "targets", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    data = compile_index(args.panel, args.focus, args.targets)
    try:
        with args.output.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        if args.output.read_bytes() != data:
            raise ValueError("refusing to overwrite an existing index") from None
    print(hashlib.sha256(data).hexdigest(), "257 reviewed rows")


if __name__ == "__main__":
    main()
