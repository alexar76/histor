"""MCP tool-set changes between UTC dates. No connection to the named server."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from histor.labels import label_access
from histor.packages import package_key
from histor.store import Store

READS = 2048
EVENTS = 40
MAX_GAP = timedelta(hours=48)
SELECTORS = ("endpoint", "name", "package", "targetId")
DATE = {"type": "string", "format": "date", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"}
CAPABILITY = {
    "capability_id": "histor.changes_by_date@v1",
    "name": "MCP server tool history by date",
    "description": (
        "Did this MCP server change its tools since a date or between two dates? Give one endpoint, registry name, "
        "package or targetId and since (YYYY-MM-DD UTC). Optional until includes that day. No saved digest needed. "
        "Returns both observations, added, removed and modified tools, intervening changes even if undone, "
        "evidence links and coverage gaps. Reads HISTOR's existing records only."
    ),
    "representative_queries": [
        "MCP tool changes since a date", "MCP server history", "did this MCP server change its tools",
        "compare MCP tools between two dates", "как изменились инструменты MCP с конкретной даты",
    ],
    "price_per_call_usd": 0.0,
    "input_schema": {
        "type": "object", "additionalProperties": False, "required": ["since"],
        "oneOf": [{"required": [key]} for key in SELECTORS],
        "properties": {
            "endpoint": {"type": "string", "maxLength": 2000, "description": "Public MCP URL without credentials or query"},
            "name": {"type": "string", "maxLength": 500, "description": "MCP registry name"},
            "package": {"type": "string", "maxLength": 500, "description": "npm:<name> or pypi:<name>"},
            "targetId": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
            "since": {**DATE, "description": "Baseline at 00:00 UTC, YYYY-MM-DD"},
            "until": {**DATE, "description": "Through this UTC day, defaults to now"},
        },
    },
    "output_schema": {
        "type": "object", "required": ["verdict", "window", "target", "before", "after", "changes", "coverage", "reasons"],
        "properties": {
            "verdict": {"type": "string", "enum": ["changed", "unchanged", "unknown"]},
            "window": {"type": "object"}, "target": {"type": ["object", "null"]},
            "before": {"type": ["object", "null"]}, "after": {"type": ["object", "null"]},
            "changes": {"type": "array"}, "coverage": {"type": "string", "enum": ["complete", "partial", "none"]},
            "reasons": {"type": "array", "items": {"type": "string"}},
            "toolCounts": {"type": "array", "description": "First observation of each consecutive tool count"},
        },
    },
}


class InvalidQuery(ValueError):
    """Invalid caller input, safe to show to the caller."""


def _day(value: Any) -> date:
    if isinstance(value, str) and re.fullmatch(DATE["pattern"], value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise InvalidQuery("use calendar dates in YYYY-MM-DD format (UTC)")


def _resolve(store: Store, query: dict) -> list[dict]:
    selectors = [k for k in SELECTORS if k in query]
    if len(selectors) != 1 or query.keys() - {*SELECTORS, "since", "until"}:
        raise InvalidQuery("send since, optional until and exactly one of endpoint, name, package or targetId")
    key = selectors[0]
    value = query[key]
    if (not isinstance(value, str) or not value or len(value) > (2000 if key == "endpoint" else 500)
            or re.search(r"[\s\\?#\x00-\x1f\x7f\ud800-\udfff]", value)):
        raise InvalidQuery("invalid server selector")
    if key == "targetId":
        if not re.fullmatch("[0-9a-f]{16}", value):
            raise InvalidQuery("targetId must be 16 lowercase hex characters")
        row = store.target(value)
        return [row] if row else []
    if key == "package":
        registry, _, package = value.partition(":")
        value = package_key(registry, package)
        if not value:
            raise InvalidQuery("use npm:<name> or pypi:<name>")
    elif key == "endpoint":
        try:
            url = urlsplit(value)
            if url.scheme not in ("http", "https") or not url.hostname or url.username is not None or url.port == 0:
                raise ValueError
        except ValueError as exc:
            raise InvalidQuery("use a public HTTP(S) URL without credentials, query or fragment") from exc
    rows = store.targets_by(name=value) if key == "name" else store.targets_by(endpoint=value)
    return [r for r in rows if not r["delisted"]] or rows


def _event(change: dict, base: str) -> dict:
    summary = change.get("summary")
    if isinstance(summary, str):
        summary = json.loads(summary)
    s = summary or {}
    moved = s.get("modified", [])
    # Keep tool names and field names, never untrusted description text or full schemas.
    return {
        "observedAt": change["observed_at"], "url": f"{base}/api/v1/changes/{change['id']}",
        "from": change["from_toolset"], "to": change["to_toolset"],
        "added": s.get("added", [])[:20], "removed": s.get("removed", [])[:20],
        "modified": [{"tool": m["tool"], "fields": sorted(m.get("fields") or {})[:12]} for m in moved[:20]],
        "detail": s.get("detail", "unknown"),
        "truncated": not summary or any(len(s.get(k, [])) > 20 for k in ("added", "removed", "modified")),
    }


def _reading(row: dict) -> dict:
    return {"observedAt": row["observed_at"], "status": row["status"], "toolSetDigest": row["toolset"],
            "toolCount": row["tool_count"], "protocolVersion": row["protocol"] or None,
            "access": label_access(json.loads(row["access"])) if row["access"] else None}


def _archived(record: dict, start: str, end: str) -> list[dict]:
    """The frozen log groups equal readings into runs. Only the two ends carry exact times.

    A run that crosses a boundary says which digest was seen there but does not tell us
    the exact time of the last read on that side. Never invent a read at midnight.
    """
    readings = []
    for r in reversed(record.get("timeline", [])):
        if r["from"] > end:
            continue
        item = {"status": r["status"], "toolSetDigest": r.get("toolSetDigest"), "toolCount": r.get("toolCount"),
                "protocolVersion": r.get("protocolVersion"), "access": None, "archived": True}
        first = {**item, "observedAt": r["from"]}
        if any(r["from"] < bound < r["until"] for bound in (start, end)):
            first["runUntil"] = r["until"]
        readings.append(first)
        if r["from"] < r["until"] <= end:
            readings.append({**item, "observedAt": r["until"]})
    return readings


def build(store: Store, query: dict, *, base: str, previous_base: str, earlier: Callable,
          now: datetime | None = None) -> dict:
    current = (now or datetime.now(UTC)).astimezone(UTC)
    first, last = _day(query.get("since")), _day(query.get("until", current.date().isoformat()))
    if first > last or last > current.date():
        raise InvalidQuery("since must not follow until and neither date may be in the future (UTC)")
    start = first.isoformat() + "T00:00:00Z"
    end = min(last.isoformat() + "T23:59:59Z", current.strftime("%Y-%m-%dT%H:%M:%SZ"))
    out: dict[str, Any] = {
        "type": "histor.changes-by-date/v1", "verdict": "unknown", "coverage": "none", "reasons": [],
        "window": {"since": start, "until": end}, "target": None, "before": None, "after": None,
        "changes": [], "toolCounts": [], "gaps": [], "sameAtBounds": None, "truncated": False,
        "scope": "Observed MTL/1 tool sets only. Changes between reads may be missed. Times are observations in UTC.",
    }
    matches = _resolve(store, query)
    archived_only = None
    if not matches and "targetId" in query:
        archived_only = earlier(query["targetId"])
        if archived_only and archived_only.get("server", {}).get("id") == query["targetId"]:
            matches = [archived_only["server"]]
    if len(matches) != 1:
        if len(matches) > 1:
            out["candidates"] = [{"targetId": t["id"], "name": t["name"], "endpoint": t["endpoint"]}
                                 for t in matches[:10]]
        out["reasons"] = ["ambiguous-target" if matches else "target-not-listed"]
        return out
    target = matches[0]
    tid = target["id"]
    out["target"] = {"id": tid, "name": target["name"], "endpoint": target["endpoint"], "page": f"{base}/s/{tid}"}
    rows, changes = store.dated_history(tid, start, end, reads=READS, events=EVENTS)
    reads = [_reading(row) for row in rows]
    events = [_event(c, base) for c in changes]
    issues = set()
    if len(rows) - int(bool(rows and rows[0]["observed_at"] <= start)) > READS:
        issues.add("read-limit")
    if not reads or reads[0]["observedAt"] > start:
        # Only the operator's configured frozen log can be consulted. No caller-supplied host.
        old = archived_only or earlier(tid)
        if old and old.get("server", {}).get("id") == tid:
            reads = _archived(old, start, end) + reads
            events += [_event(c, previous_base) for c in old.get("changes", [])
                       if c.get("target_id") == tid and start < c["observed_at"] <= end
                       and c.get("from_toolset") != c.get("to_toolset")]
            if len(old.get("changes", [])) >= 20 and old["changes"][-1]["observed_at"] > start:
                issues.add("archive-limit")
    reads.sort(key=lambda r: r["observedAt"])
    events.sort(key=lambda e: e["observedAt"])
    prior = [r for r in reads if r["observedAt"] <= start]
    window = [r for r in reads if start < r["observedAt"] <= end]
    before = prior[-1] if prior else None
    samples = prior[-1:] + window
    after = samples[-1] if samples else None
    out.update(before=before, after=after)
    # Large schemas stay behind their evidence links. Bound the total response even
    # when several dozen changes each include long, externally supplied names.
    remaining = 48_000
    for event in events[:EVENTS]:
        size = len(json.dumps(event).encode())
        if event["truncated"]:
            issues.add("detail-limit")
        if size > remaining:
            issues.add("detail-limit")
            event.update(added=[], removed=[], modified=[], truncated=True)
        else:
            remaining -= size
        out["changes"].append(event)
    if len(events) > EVENTS:
        issues.add("event-limit")
    out["truncated"] = bool(issues)
    if not before:
        issues.add("no-baseline")
    if not window:
        issues.add("no-later-read")
    if any("runUntil" in r for r in samples):
        issues.add("archive-time-range")
    successful = [r for r in samples if r["status"] == "ok" and r["toolSetDigest"]]
    # Archived logs may still have the runs after detailed change records have aged out.
    # A count transition alone does not identify any particular added or removed tool.
    counts = out["toolCounts"]
    for r in successful:
        if r["toolCount"] is None or (counts and counts[-1]["count"] == r["toolCount"]):
            continue
        if len(counts) == EVENTS + 1:
            issues.add("count-limit")
            out["truncated"] = True
            break
        counts.append({"observedAt": r["observedAt"], "count": r["toolCount"]})
    if len(successful) != len(samples):
        issues.add("failed-read")
        out["gaps"] = [{"at": r["observedAt"], "status": r["status"]} for r in samples
                       if r["status"] != "ok" or not r["toolSetDigest"]][:10]
    if any(a["observedAt"] == b["observedAt"] for a, b in zip(samples, samples[1:], strict=False)):
        issues.add("ambiguous-time")
    # Don't call an unobserved week stable. Bounded coverage also applies to the two edges.
    times = [datetime.fromisoformat(r["observedAt"]) for r in samples] + [datetime.fromisoformat(end)]
    if any(b - a > MAX_GAP for a, b in zip(times, times[1:], strict=False)):
        issues.add("observation-gap")
    if any(r["access"] != successful[0]["access"] for r in successful):
        issues.add("access-changed")
    if len({r["protocolVersion"] for r in successful}) > 1:
        issues.add("protocol-changed")
    changed = len({r["toolSetDigest"] for r in successful}) > 1 or bool(events)
    if (before and after and before in successful and after in successful and window
            and before["protocolVersion"] == after["protocolVersion"] and before["access"] == after["access"]
            and "ambiguous-time" not in issues):
        out["sameAtBounds"] = before["toolSetDigest"] == after["toolSetDigest"]
    # A switch of logs may change the observed set without an event in either log.
    pairs = {(event["observedAt"], event["from"], event["to"]) for event in events}
    for left, right in zip(successful, successful[1:], strict=False):
        if left["toolSetDigest"] != right["toolSetDigest"] and (
            right["observedAt"], left["toolSetDigest"], right["toolSetDigest"]
        ) not in pairs:
            issues.add("missing-diff")
    if len(successful) < 2:
        issues.add("insufficient-observations")
    out["coverage"] = ("partial" if issues else "complete") if successful or events else "none"
    out["reasons"] = sorted(issues)
    if not issues:
        out["verdict"] = "changed" if changed else "unchanged"
    elif changed and not issues.intersection({"access-changed", "ambiguous-time"}) and (
        "protocol-changed" not in issues or out["sameAtBounds"] is False
    ):
        # A client may negotiate another protocol in the middle. If both ends still
        # differ under the same protocol we have evidence of a change, with a caveat.
        out["verdict"] = "changed"
    return out
