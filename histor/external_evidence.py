"""An opt-in, read-only index of third-party statements. Never part of the log."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

INDEX_SHA256 = "562ec36c03e4c4b334de2ba5187cda661d3bfefb23aa9d17da360edd89436212"
REPORT = "https://scraperwatch.com/mcp-changes/2026-12/"
LIMIT = 32


class ExternalEvidence:
    def __init__(self, path: str):
        with Path(path).open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
        if hashlib.sha256(raw).hexdigest() != INDEX_SHA256:
            raise ValueError("unreviewed or damaged external evidence index")
        data = json.loads(raw)
        self.source = data["sourceSha256"]
        self.by_address: dict[tuple[str, str], list[dict]] = {}
        for record in data["records"]:
            identity = (record.pop("targetId"), record.pop("endpointSha256"))
            self.by_address.setdefault(identity, []).append(record)

    def lookup(self, history: dict) -> dict | None:
        target = history.get("target")
        if not target or not target.get("endpoint"):
            return None
        identity = target["id"], hashlib.sha256(target["endpoint"].encode()).hexdigest()
        window = history["window"]
        focus = history.get("filter", {})
        matches = []
        for record in self.by_address.get(identity, []):
            if not window["since"][:10] <= record["day"] <= window["until"][:10]:
                continue
            if any(k in focus and focus[k] != record[k] for k in ("tool", "field")):
                continue
            changes = [c for c in record["arguments"] if _matches(c, focus)]
            if changes:
                matches.append({**record, "arguments": changes})
        if not matches:
            return None
        return {
            "kind": "third-party-report", "provider": "ScraperWatch", "report": REPORT,
            "source": REPORT + "f7-verdicts.csv", "sourceSha256": self.source,
            "scope": "Source-reported days and selected input edits only. No HISTOR observation or verdict.",
            "total": len(matches), "truncated": len(matches) > LIMIT, "records": matches[:LIMIT],
        }


def _matches(change: dict, focus: dict) -> bool:
    if "fromType" in focus and focus["fromType"] not in change.get("lostTypes", [change.get("fromType")]):
        return False
    return all(k not in focus or change.get(k) == focus[k] for k in ("argument", "operation", "toType"))
