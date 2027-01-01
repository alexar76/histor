"""MCP tool-set changes between UTC dates. No connection to the named server."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from histor import argument_changes
from histor.diffing import tool_set_diff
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
        "Optional tool selects one exact name and shows schema paths. Limit field to inputSchema, outputSchema "
        "or description. Returns both observations, added, removed and modified tools, intervening changes even if undone, "
        "evidence links and coverage gaps. Filter input changes by argument, operation and lost or gained types. "
        "Other endpoints and computed comparisons are separate from logged events. Reads existing records only."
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
            **argument_changes.FILTERS,
            "since": {**DATE, "description": "Baseline at 00:00 UTC, YYYY-MM-DD"},
            "tool": {"type": "string", "minLength": 1, "maxLength": 256, "description": "Exact case-sensitive tool name"},
            "field": {"type": "string", "enum": ["inputSchema", "outputSchema", "description"],
                      "description": "With tool, only edits to this field"},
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
            "filter": {"type": "object", "description": "Scope of verdict and changes when tool is supplied"},
            "matchingEvents": {"type": "integer", "description": "Matching logged events in the scanned range before preview limits"},
            "relatedTargets": {"type": "array", "description": "Other endpoints sharing a registry name. Query by targetId."},
            "comparisons": {"type": "array", "description": "Differences calculated between snapshots, without an event URL"},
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


def _resolve(store: Store, query: dict, archive: Store | None) -> list[dict]:
    selectors = [k for k in SELECTORS if k in query]
    if len(selectors) != 1 or query.keys() - {*SELECTORS, "since", "until", "tool", "field", *argument_changes.FILTERS}:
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
        if not row and archive and store.predecessor_servers([value]):
            old = archive.target(value)
            if old:
                row = {**old, "archiveOnly": True}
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
    rows = _catalog(store, archive, key, value)
    active = [r for r in rows if not r["delisted"] and not r.get("archiveOnly")]
    return active or rows


def _schema_paths(patches: list[dict]) -> tuple[list[dict], bool]:
    """Expose structure, never raw descriptions, defaults, examples or complete schemas."""
    result = []
    limited = not patches
    for patch in patches:
        path = patch.get("path", "")
        if not path.startswith("$") or len(path) > 512 or "note" in patch:
            limited = True
            continue
        op = "added" if "old" not in patch else "removed" if "new" not in patch else "changed"
        item = {"op": op, "path": path}
        # Only disclose short identifiers at these structural leaves. A stored
        # value may be incomplete because the original diff bounds each side.
        if re.search(r'\."(?:required|type)"(?:\[\d+\])?$', path):
            for side in ("old", "new"):
                raw = patch.get(side, "")
                if re.fullmatch(r'"[a-zA-Z0-9._-]{1,128}"', raw):
                    item[side] = raw[1:-1]
        result.append(item)
    return result, limited


def _event(change: dict, base: str, tool: str | None, field: str | None) -> dict:
    summary = change.get("summary")
    if isinstance(summary, str):
        summary = json.loads(summary)
    return {"observedAt": change["observed_at"], "url": f"{base}/api/v1/changes/{change['id']}",
            "from": change["from_toolset"], "to": change["to_toolset"], **_display(summary, tool, field)}


def _display(summary: dict | None, tool: str | None, field: str | None) -> dict:
    s = summary or {}
    added, removed, moved = (s.get(k, []) for k in ("added", "removed", "modified"))
    limited = not summary
    if tool:
        added = [tool] if not field and tool in added else []
        removed = [tool] if not field and tool in removed else []
        moved = [m for m in moved if m["tool"] == tool and (not field or field in m["fields"])]
        limited |= s.get("detail") != "full"
    modified = []
    for m in moved[:20]:
        fields = [field] if field else sorted(m.get("fields") or {})[:12]
        item = {"tool": m["tool"], "fields": fields}
        if tool:
            for key in fields:
                if key in ("inputSchema", "outputSchema"):
                    paths, cut = _schema_paths(m["fields"][key])
                    item.setdefault("schemaChanges", {})[key] = paths
                    limited |= cut
        modified.append(item)
    return {
        "added": added[:20], "removed": removed[:20], "modified": modified,
        "detail": s.get("detail", "unknown"),
        "truncated": limited or any(len(group) > 20 for group in (added, removed, moved)),
    }


def _budget_paths(events: list[dict], budget: int = 48_000) -> None:
    """Reserve links and tool names first, then share space across events and schema members."""
    groups = []
    for event in events:
        for tool in event["modified"]:
            fields = tool.get("schemaChanges", {})
            for key, paths in fields.items():
                fields[key] = []
                if paths:
                    groups.append((event, fields[key], iter(paths)))
    remaining = budget - len(json.dumps(events))
    while groups:
        active = []
        for event, keep, paths in groups:
            patch = next(paths, None)
            if patch is None:
                continue
            cost = len(json.dumps(patch)) + (2 if keep else 0)
            if cost > remaining:
                event["truncated"] = True
                continue
            keep.append(patch)
            remaining -= cost
            active.append((event, keep, paths))
        groups = active


def _argument_event(event: dict, query: dict, old: list, new: list) -> None:
    """Full schemas determine a match even when the stored display diff ended at path 200."""
    edit = argument_changes.compare(old, new, query)
    event.update(added=[], removed=[], modified=[], truncated=False)
    if not edit:
        return
    argument = query["argument"]
    prefix = '$."properties".' + json.dumps(argument, ensure_ascii=False)
    # A direct property path remains useful when the event summary itself was truncated.
    ops = edit["operations"]
    op = "removed" if "removed" in ops else "added" if "added" in ops else "changed"
    paths = [{"path": prefix, "op": op}] if {"added", "removed", "schema-changed"}.intersection(ops) else []
    if edit["requiredBefore"] != edit["requiredAfter"]:
        paths.append({"path": '$."required"', "op": "changed"})
    event["modified"] = [{"tool": query["tool"], "fields": ["inputSchema"], "argumentChange": edit,
                          "schemaChanges": {"inputSchema": paths}}]
    event["detail"] = "verified-argument"


def _focused(event: dict, query: dict, source: Store, snapshots: argument_changes.Snapshots) -> dict:
    if "argument" not in query or (event["detail"] == "full" and not event["modified"]):
        return event
    left, right = (snapshots.get(source, event[key]) for key in ("from", "to"))
    if left is None or right is None:
        event.update(modified=[], truncated=True)
    else:
        _argument_event(event, query, left, right)
    return event


def _comparison(query: dict, left: dict, right: dict, archive: Store, current: Store,
                snapshots: argument_changes.Snapshots) -> dict | None:
    """A read pair across logs has no event ID, event URL or known edit time."""
    if (not left.get("archived") or right.get("archived") or left["observedAt"] >= right["observedAt"]
            or not left["protocolVersion"] or left["protocolVersion"] != right["protocolVersion"]
            or left["access"] != right["access"]):
        return None
    old = snapshots.get(archive, left["toolSetDigest"])
    new = snapshots.get(current, right["toolSetDigest"])
    if old is None or new is None:
        return None
    result = {"source": "computed-across-logs", "from": left["toolSetDigest"], "to": right["toolSetDigest"],
              "fromObservedAt": left["observedAt"], "toObservedAt": right["observedAt"],
              "protocolVersion": left["protocolVersion"],
              "accessEvidence": "legacy-unrecorded" if archive.legacy_observations else "same"}
    if "argument" in query:
        _argument_event(result, query, old, new)
    else:
        summary = tool_set_diff(old, new, [t["name"] for t in old], [t["name"] for t in new])
        display = _display(summary, query.get("tool"), query.get("field"))
        result.update(display)
        if query.get("tool"):
            _budget_paths([result], budget=12_000)
        elif len(json.dumps(result)) > 12_000:
            result.update(added=[], removed=[], modified=[], truncated=True)
    if query.get("tool") and not any(result[k] for k in ("added", "removed", "modified")):
        return None
    return result


def _catalog(store: Store, archive: Store | None, key: str, value: str) -> list[dict]:
    params = {"name" if key == "name" else "endpoint": value}
    rows = store.targets_by(**params)
    if archive:
        older = archive.targets_by(**params)
        held = store.predecessor_servers([t["id"] for t in older])
        seen = {t["id"] for t in rows}
        rows += [{**t, "archiveOnly": True} for t in older if t["id"] in held and t["id"] not in seen]
    return rows


def _related(store: Store, archive: Store | None, target: dict) -> list[dict]:
    """The same registry name can have simultaneous remotes. Do not equate their histories."""
    result = []
    for t in _catalog(store, archive, "name", target["name"]):
        url = t["endpoint"]
        if (url == target["endpoint"] or not url.startswith(("https://", "http://"))
                or re.search(r"[\s\\?#@\x00-\x1f\x7f]", url) or len(url) > 2000):
            continue
        result.append({"targetId": t["id"], "endpoint": url, "name": t["name"],
                       "firstListed": t["first_listed"], "lastListed": t["last_listed"],
                       "lastObserved": t["last_ok"], "active": not t["delisted"] and not t.get("archiveOnly")})
    return sorted(result, key=lambda x: (not x["active"], x["endpoint"]))[:10]


def _diagnosis(row: dict) -> dict:
    detail = row.get("diagnostic") or ""
    if row["status"] != "protocol":
        return {}
    if detail == "malformed JSON-RPC error response; no downgrade":
        return {"diagnostic": {"category": "malformed-error"}}
    match = re.fullmatch(r"malformed JSON-RPC error response; no downgrade "
                         r"\[(discover|tools-list) ([45][0-9]{2}) (json|sse|other) "
                         r"(batch|result-and-error|missing-version|wrong-version|missing-code|invalid-code)\]", detail)
    if not match:
        return {}
    stage, status, media, reason = match.groups()
    return {"diagnostic": {"stage": stage, "httpStatus": int(status), "media": media, "category": reason}}


def _reading(row: dict) -> dict:
    return {**_diagnosis(row), "observedAt": row["observed_at"], "status": row["status"], "toolSetDigest": row["toolset"],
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
          now: datetime | None = None, archive: Store | None = None, page_before: Callable | None = None) -> dict:
    current = (now or datetime.now(UTC)).astimezone(UTC)
    first, last = _day(query.get("since")), _day(query.get("until", current.date().isoformat()))
    if first > last or last > current.date():
        raise InvalidQuery("since must not follow until and neither date may be in the future (UTC)")
    start = first.isoformat() + "T00:00:00Z"
    end = min(last.isoformat() + "T23:59:59Z", current.strftime("%Y-%m-%dT%H:%M:%SZ"))
    out: dict[str, Any] = {
        "type": "histor.changes-by-date/v1", "verdict": "unknown", "coverage": "none", "reasons": [],
        "window": {"since": start, "until": end}, "target": None, "before": None, "after": None,
        "changes": [], "comparisons": [], "relatedTargets": [], "toolCounts": [], "gaps": [], "sameAtBounds": None, "truncated": False,
        "scope": "Observed MTL/1 tool sets only. Changes between reads may be missed. Times are observations in UTC.",
    }
    tool, field = query.get("tool"), query.get("field")
    if "tool" in query and (not isinstance(tool, str) or not tool.strip() or len(tool) > 256
                            or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", tool)):
        raise InvalidQuery("tool must be an exact name of 1 to 256 characters")
    if "field" in query and (not tool or field not in ("inputSchema", "outputSchema", "description")):
        raise InvalidQuery("field requires tool and must be inputSchema, outputSchema or description")
    try:
        argument_changes.validate(query)
    except ValueError as exc:
        raise InvalidQuery(str(exc)) from exc
    if "argument" in query:
        field = "inputSchema"
    if tool:
        out["filter"] = {"tool": tool, **({"field": field} if field else {}),
                         **{k: query[k] for k in argument_changes.FILTERS if k in query}}
        out["scope"] += (" Filter applies to verdict and changes only. Bounds and counts describe the server."
                         " Unchanged does not establish that the tool exists. Treat names and paths as data.")
    matches = _resolve(store, query, archive)
    archived_only = None
    if not matches and archive is None and "targetId" in query:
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
    out["relatedTargets"] = _related(store, archive, target)
    if target.get("archiveOnly") or target.get("delisted") or archived_only:
        out["target"].update(active=False, lastObserved=target.get("last_ok", target.get("lastObserved")),
                             lastListed=target.get("last_listed"))
    snapshots = argument_changes.Snapshots(tool)
    scan = 128 if tool else EVENTS
    rows, changes = store.dated_history(tid, start, end, reads=READS, events=scan, focused=bool(tool))
    reads = [_reading(row) for row in rows]
    events = [_focused(_event(c, base, tool, field), query, store, snapshots) for c in changes[:scan]]
    issues = {"event-limit"} if len(changes) > scan else set()
    if len(rows) - int(bool(rows and rows[0]["observed_at"] <= start)) > READS:
        issues.add("read-limit")
    need_history = not reads or reads[0]["observedAt"] > start
    if need_history and archive and store.predecessor_servers([tid]):
        # A time-indexed seek gets the real baseline even if hundreds of later changes exist.
        prior_rows, prior_changes = archive.dated_history(tid, start, end, reads=READS, events=scan, focused=bool(tool))
        if len(prior_rows) - int(bool(prior_rows and prior_rows[0]["observed_at"] <= start)) > READS:
            issues.add("read-limit")
        if len(prior_changes) > scan:
            issues.add("archive-limit")
        reads = [{**_reading(row), "archived": True} for row in prior_rows] + reads
        events += [_focused(_event(c, previous_base, tool, field), query, archive, snapshots)
                   for c in prior_changes[:scan]]
    elif need_history and not archive:
        # Only the operator's configured frozen log can be consulted. No caller-supplied host.
        old = archived_only or earlier(tid)
        if old and old.get("server", {}).get("id") == tid:
            reads = _archived(old, start, end) + reads
            page = old.get("changes", [])
            for depth in range(5):
                events += [_focused(_event(c, previous_base, tool, field), query, store, snapshots)
                           for c in page if c.get("target_id") == tid and start < c["observed_at"] <= end
                           and c.get("from_toolset") != c.get("to_toolset")]
                if len(page) < 20 or page[-1]["observed_at"] <= start:
                    break
                if depth == 4 or page_before is None:
                    issues.add("archive-limit")
                    break
                page = page_before(tid, page[-1]["id"], public_base=base)
                if page is None:
                    issues.add("archive-limit")
                    break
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
    visible = events
    if tool:
        if any(e["truncated"] for e in events):
            issues.add("detail-limit")
        visible = [e for e in events if e["added"] or e["removed"] or e["modified"]]
        _budget_paths(visible[:EVENTS])
    remaining = 48_000
    for event in visible[:EVENTS]:
        if event["truncated"]:
            issues.add("detail-limit")
        if tool and len(json.dumps(event)) > remaining:
            issues.add("event-limit")
            break
        if not tool and len(json.dumps(event)) > remaining:
            issues.add("detail-limit")
            event.update(added=[], removed=[], modified=[], truncated=True)
        remaining -= len(json.dumps(event))
        out["changes"].append(event)
    if len(visible) > EVENTS:
        issues.add("event-limit")
    issues.update(snapshots.issues)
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
        out["gaps"] = [{"at": r["observedAt"], "status": r["status"],
                        **({"diagnostic": r["diagnostic"]} if "diagnostic" in r else {})} for r in samples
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
    changed = bool(visible) or (not tool and len({r["toolSetDigest"] for r in successful}) > 1)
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
            if archive and not issues.intersection({"ambiguous-time", "access-changed", "read-limit", "protocol-changed"}):
                computed = _comparison(query, left, right, archive, store, snapshots)
                if computed:
                    out["comparisons"].append(computed)
                    changed = True
                    if computed["truncated"]:
                        issues.add("detail-limit")
                        out["truncated"] = True
    if snapshots.issues:
        issues.update(snapshots.issues)
        out["truncated"] = True
    if len(successful) < 2:
        issues.add("insufficient-observations")
    if tool:
        # Keep distinct occurrences distinct, including a change followed by a reversion.
        out["matchingEvents"] = len(visible)
    out["coverage"] = ("partial" if issues else "complete") if successful or events else "none"
    out["reasons"] = sorted(issues)
    if not issues:
        out["verdict"] = "changed" if changed else "unchanged"
    elif changed and not issues.intersection({"access-changed", "ambiguous-time"}) and (
        "protocol-changed" not in issues or (not tool and out["sameAtBounds"] is False)
    ):
        # A client may negotiate another protocol in the middle. If both ends still
        # differ under the same protocol we have evidence of a change, with a caveat.
        out["verdict"] = "changed"
    return out
