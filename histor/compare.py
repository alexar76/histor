"""Compare two public observations of the same target without making a new log entry."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote, urlsplit

from histor import upgrade_brief
from histor.check import SRI
from histor.labels import OBSERVATION
from histor.store import Store

TYPE = "histor.compare/v1"
MAX_OBSERVATIONS = 400
MAX_CHANGES = 50
_TARGET_ID = r"[0-9a-f]{16}"
_TIME = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})"
_SELECTORS = {
    "endpoint": {"type": "string", "maxLength": 2000, "format": "uri"},
    "targetId": {"type": "string", "pattern": f"^{_TARGET_ID}$"},
    "previousToolSetDigest": {"type": "string", "pattern": SRI.pattern},
    "toolSetDigest": {"type": "string", "pattern": SRI.pattern},
    "beforeAt": {"type": "string", "format": "date-time"},
    "afterAt": {"type": "string", "format": "date-time"},
}
REQUEST_SCHEMA = {
    **upgrade_brief.PUBLIC_REQUEST_SCHEMA,
    "required": ["previousToolSetDigest", "toolSetDigest", "workflows"],
    "oneOf": [{"required": ["endpoint"]}, {"required": ["targetId"]}],
    "properties": {**upgrade_brief.PUBLIC_REQUEST_SCHEMA["properties"], **_SELECTORS},
}


@dataclass(frozen=True)
class Comparison:
    endpoint: str | None
    target_id: str | None
    before_digest: str
    after_digest: str
    before_at: str | None
    after_at: str | None
    workflows: list[dict[str, Any]]
    lang: str


def _time(body: dict[str, Any], key: str) -> str | None:
    if key not in body:
        return None
    value = body[key]
    if isinstance(value, str) and re.fullmatch(_TIME, value):
        try:
            return datetime.fromisoformat(value).astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        except (ValueError, OverflowError):
            pass
    raise upgrade_brief.InvalidInput(f"{key} must be an RFC 3339 timestamp")


def _valid_endpoint(value: Any) -> bool:
    if (not isinstance(value, str) or not 1 <= len(value) <= 2000 or
            re.search(r"[\s\\?#\x00-\x1f\x7f\ud800-\udfff]", value)):
        return False
    try:
        url = urlsplit(value)
        return bool(url.scheme in ("https", "http") and url.hostname and
                    url.username is None and url.password is None)
    except ValueError:
        return False


def parse_request(raw: bytes) -> Comparison:
    body = upgrade_brief.load_public_request(raw)
    if not isinstance(body, dict) or body.keys() - REQUEST_SCHEMA["properties"].keys():
        raise upgrade_brief.InvalidInput("invalid comparison request fields")
    if ("endpoint" in body) == ("targetId" in body):
        raise upgrade_brief.InvalidInput("use exactly one of endpoint or targetId")
    endpoint, target_id = body.get("endpoint"), body.get("targetId")
    if "endpoint" in body and not _valid_endpoint(endpoint):
        raise upgrade_brief.InvalidInput("endpoint must be an HTTP(S) URL without credentials, query, or fragment")
    if "targetId" in body and (not isinstance(target_id, str) or not re.fullmatch(_TARGET_ID, target_id)):
        raise upgrade_brief.InvalidInput("targetId must be a HISTOR target id")
    before, after = body.get("previousToolSetDigest"), body.get("toolSetDigest")
    if not all(isinstance(digest, str) and SRI.fullmatch(digest) for digest in (before, after)):
        raise upgrade_brief.InvalidInput("both tool-set digests must use mcp-tool-set-digest/1")
    workflows, lang = upgrade_brief.public_workflows({key: body[key] for key in ("workflows", "lang") if key in body})
    return Comparison(endpoint, target_id, before, after, _time(body, "beforeAt"), _time(body, "afterAt"),
                      workflows, lang)


def _provenance(row: dict[str, Any], label: dict[str, Any] | None, tree_size: int) -> dict[str, Any]:
    toolset = row["toolset"]
    subject = row["subject"]
    label_url = f"/api/v1/labels/{quote(label['id'], safe='')}" if label else None
    return {
        "observedAt": row["observed_at"], "protocolVersion": row["protocol"] or None,
        "serverVersion": row["server_version"], "packageVersion": row["package_version"],
        "registryVersion": row["registry_version"],
        "toolSetDigest": toolset, "toolSetUrl": f"/api/v1/toolsets/{quote(toolset, safe='')}",
        "subjectDigest": subject, "descriptorUrl": f"/api/v1/descriptors/{quote(subject, safe='')}" if subject else None,
        "labelId": label["id"] if label else None, "labelUrl": label_url,
        "labelObservedAt": label["observed_at"] if label else None,
        "proofUrl": f"{label_url}/proof?tree_size={tree_size}" if label_url else None,
    }


def _contract_change(row: dict[str, Any], selected: set[str]) -> dict[str, Any]:
    summary = json.loads(row["summary"]) if row["summary"] is not None else None
    names = set()
    if summary is not None:
        names.update(summary.get("added", []))
        names.update(summary.get("removed", []))
        names.update(item["tool"] for item in summary.get("modified", []))
    path = f"/api/v1/changes/{row['id']}"
    two_digests = row["from_toolset"] and row["to_toolset"] and row["from_toolset"] != row["to_toolset"]
    return {
        "changeId": row["id"], "observedAt": row["observed_at"],
        "beforeToolSetDigest": row["from_toolset"], "afterToolSetDigest": row["to_toolset"],
        "changeUrl": path, "evidenceUrl": path + "/evidence" if two_digests and row["published_label"] else None,
        "affectedTools": sorted(names & selected),
        "toolChangesCoverage": ("unknown" if summary is None else
                                "full" if summary.get("detail") == "full" else "names-only"),
    }


def _instruction_read(row: dict[str, Any]) -> bool:
    """Successful readings can still lack instructions coverage."""
    return bool(row["protocol"] and row["toolset"] and row["instructions"] is not None)


def _history(readings: list[dict[str, Any]], changes: list[dict[str, Any]], before: dict[str, Any],
             selected: set[str]) -> dict[str, Any]:
    reads_truncated = len(readings) > MAX_OBSERVATIONS
    instruction_changes = []
    previous = before if _instruction_read(before) else None
    any_known = all_known = previous is not None
    failures = 0
    for row in readings[:MAX_OBSERVATIONS]:
        if row["status"] != "ok":
            failures += 1
        if row["status"] != "ok" or not _instruction_read(row):
            previous = None
            all_known = False
            continue
        any_known = True
        if previous is not None:
            if row["protocol"] != previous["protocol"]:
                all_known = False
            elif row["instructions"] != previous["instructions"]:
                instruction_changes.append({
                    "beforeObservedAt": previous["observed_at"], "observedAt": row["observed_at"],
                    "beforeDigest": previous["instructions"], "afterDigest": row["instructions"],
                })
        previous = row
    coverage = "known" if all_known and not reads_truncated else "partial" if any_known else "unknown"
    return {
        "changes": [_contract_change(row, selected) for row in changes[:MAX_CHANGES]],
        "instructionsChanges": instruction_changes, "instructionsCoverage": coverage,
        "observationsExamined": min(len(readings), MAX_OBSERVATIONS), "failedObservations": failures,
        "truncated": reads_truncated or len(changes) > MAX_CHANGES,
    }


def build(store: Store, query: Comparison, *, log_origin: str) -> dict[str, Any]:
    response: dict[str, Any] = {
        "type": TYPE, "status": "unknown", "reason": None, "logOrigin": log_origin,
        "scope": "public-observations", "target": None, "sth": None, "before": None, "after": None,
        "history": _history([], [], {"protocol": None, "toolset": None, "instructions": None}, set()),
        "instructions": {"status": "unknown", "beforeDigest": None, "afterDigest": None}, "report": None,
    }
    if query.target_id:
        target = store.target(query.target_id)
    else:
        candidates = store.targets_by(endpoint=query.endpoint)
        target = candidates[0] if candidates else None
    if target is None:
        return {**response, "reason": "target-not-listed"}
    target_id = target["id"]
    response["target"] = {"id": target_id, "endpoint": target["endpoint"], "page": f"/s/{target_id}",
                          "lastAttemptedAt": target["last_attempt"], "lastSuccessfulAt": target["last_ok"],
                          "lastStatus": target["last_status"]}
    if query.before_at is None and query.before_digest == query.after_digest:
        return {**response, "reason": "before-time-required"}

    after = store.comparison_reading(target_id, query.after_digest, at=query.after_at)
    if after is None or after["toolset"] != query.after_digest:
        return {**response, "reason": "after-not-observed"}
    before = store.comparison_reading(target_id, query.before_digest, at=query.before_at,
                                      before=after["observed_at"] if query.before_at is None else None)
    if before is None or before["toolset"] != query.before_digest:
        return {**response, "reason": "before-not-observed"}
    if before["observed_at"] >= after["observed_at"]:
        return {**response, "reason": "observation-order"}
    if before["ambiguous"] or after["ambiguous"]:
        return {**response, "reason": "ambiguous-observation-time"}

    head = store.latest_sth()
    tree_size = head["treeSize"] if head else 0
    response["sth"] = head
    for key, row in (("before", before), ("after", after)):
        label = (store.comparison_anchor(target_id, row["subject"], row["observed_at"], tree_size, OBSERVATION)
                 if tree_size and row["subject"] else None)
        response[key] = _provenance(row, label, tree_size)
    if not response["before"]["proofUrl"] or not response["after"]["proofUrl"]:
        return {**response, "reason": "proof-unavailable"}

    readings, changes = store.comparison_history(
        target_id, before["observed_at"], after["observed_at"], after["id"], tree_size=tree_size,
        observation_limit=MAX_OBSERVATIONS + 1, change_limit=MAX_CHANGES + 1,
    )
    selected = {name for workflow in query.workflows for name in workflow["tools"]}
    response["history"] = _history(readings, changes, before, selected)
    instruction_status = "unknown"
    if _instruction_read(before) and _instruction_read(after) and before["protocol"] == after["protocol"]:
        instruction_status = "changed" if before["instructions"] != after["instructions"] else "unchanged"
    response["instructions"] = {"status": instruction_status,
                                "beforeDigest": before["instructions"], "afterDigest": after["instructions"]}

    blobs = store.blob_text(query.before_digest, "toolset"), store.blob_text(query.after_digest, "toolset")
    report = upgrade_brief.build_comparison_report(target_id, blobs, (before, after), query.workflows,
                                                    lang=query.lang)
    if report is None:
        return {**response, "status": "partial", "reason": "snapshot-unavailable"}
    return {**response, "status": "compared", "report": report}
