"""Local, structural comparisons of one input argument. Never replay a caller's request."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import OrderedDict
from typing import Any

from histor.store import Store
from histor.subject import MtlError, tool_set_digest

TYPES = ("array", "boolean", "integer", "null", "number", "object", "string")
OPERATIONS = ("added", "removed", "required", "optional", "type-changed", "enum-added", "enum-removed",
              "constraint-changed", "description-changed", "item-required", "item-optional", "schema-changed")
FILTERS = {
    "argument": {"type": "string", "minLength": 1, "maxLength": 256,
                 "description": "Exact top-level input property. Requires tool. Dots and brackets are literal."},
    "operation": {"type": "string", "enum": list(OPERATIONS), "description": "Only this edit to argument"},
    "fromType": {"type": "string", "enum": list(TYPES), "description": "Type lost in a type-changed edit"},
    "toType": {"type": "string", "enum": list(TYPES), "description": "Type gained in a type-changed edit"},
}


def validate(query: dict) -> None:
    if not FILTERS.keys() & query.keys():
        return
    name = query.get("argument")
    if (not query.get("tool") or query.get("field", "inputSchema") != "inputSchema"
            or not isinstance(name, str) or not name.strip() or len(name) > 256
            or re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", name)):
        raise ValueError("use tool and an exact argument name of 1 to 256 characters with inputSchema")
    if "operation" in query and query["operation"] not in OPERATIONS:
        raise ValueError("unknown argument operation")
    if "fromType" in query or "toType" in query:
        if (query.get("operation") != "type-changed" or query.get("fromType") == query.get("toType")
                or any(query[k] not in TYPES for k in ("fromType", "toType") if k in query)):
            raise ValueError("use fromType or toType with type-changed and distinct JSON Schema types")


# Cache only the fact that a byte string matched its MTL/1 digest. Never retain schemas or skip
# a check for a different blob that happens to be stored under the same key.
_verified: OrderedDict[tuple[str, bytes], None] = OrderedDict()
_lock = threading.Lock()


def _verify(raw: bytes, digest: str, tools: list) -> bool:
    key = digest, hashlib.sha256(raw).digest()
    with _lock:
        if key in _verified:
            _verified.move_to_end(key)
            return True
    if tool_set_digest(tools)[0] != digest:
        return False
    with _lock:
        _verified[key] = None
        if len(_verified) > 2048:
            _verified.popitem(last=False)
    return True


class Snapshots:
    """Bound database reads and keep at most the selected tool per digest for a focused query."""

    def __init__(self, tool: str | None) -> None:
        self.tool = tool
        self.remaining = 32 * 1024 * 1024 if tool else 6 * 1024 * 1024
        self.cache: dict[tuple[Store, str], list | None] = {}
        self.issues: set[str] = set()

    def get(self, store: Store, digest: str) -> list | None:
        key = store, digest
        if key in self.cache:
            return self.cache[key]
        if len(self.cache) >= 64 or self.remaining <= 0:
            self.issues.add("snapshot-limit")
            return None
        self.cache[key] = None
        text = store.history_blob(digest, min(self.remaining, 4 * 1024 * 1024))
        if text is None:
            self.issues.add("snapshot-limit" if store.has_blob(digest, "toolset") else "snapshot-missing")
            return None
        raw = text.encode("utf-8")
        self.remaining -= len(raw)
        if self.remaining < 0 or len(raw) > 4 * 1024 * 1024:
            self.issues.add("snapshot-limit")
            return None
        try:
            tools = json.loads(raw)
            if not isinstance(tools, list) or not _verify(raw, digest, tools):
                self.issues.add("snapshot-invalid")
                return None
        except (MtlError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError):
            self.issues.add("snapshot-invalid")
            return None
        self.cache[key] = [t for t in tools if t["name"] == self.tool] if self.tool else tools
        return self.cache[key]


def _obj(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _values(schema: dict, key: str) -> set[str]:
    items = schema.get(key)
    return {item for item in items if isinstance(item, str)} if isinstance(items, list) else set()


def _types(node: Any) -> set[str]:
    schema = _obj(node)
    kind = schema.get("type")
    found = {kind} if isinstance(kind, str) else _values(schema, "type")
    for union in ("anyOf", "oneOf"):
        if isinstance(schema.get(union), list):
            for member in schema[union]:
                found.update(_types(member))
    return found.intersection(TYPES)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _enum(node: Any) -> set[str]:
    """Declared choices of a property or its items, including nullable wrappers."""
    schema = _obj(node)
    choices = {_json(v) for v in schema["enum"]} if isinstance(schema.get("enum"), list) else set()
    for union in ("anyOf", "oneOf"):
        if isinstance(schema.get(union), list):
            for member in schema[union]:
                choices.update(_enum(member))
    if "items" in schema:
        choices.update(_enum(schema["items"]))
    return choices


def compare(before: list, after: list, query: dict) -> dict | None:
    """Compare membership, not required-array offsets. A tool add/remove is not an argument edit."""
    if len(before) != 1 or len(after) != 1:
        return None
    left, right = (_obj(tools[0].get("inputSchema")) for tools in (before, after))
    key = query["argument"]
    a, b = (_obj(item.get("properties")) for item in (left, right))
    old, new = a.get(key), b.get(key)
    was, now = (key in _values(item, "required") for item in (left, right))
    ops: list[str] = []
    if (key in a) != (key in b):
        ops.append("added" if key in b else "removed")
    if was != now:
        if now:
            ops.append("required")
        elif key in b:
            ops.append("optional")
    x, y = _types(old), _types(new)
    if key in a and key in b and _json(old) != _json(new):
        if x != y:
            ops.append("type-changed")
        prev, following = _enum(old), _enum(new)
        if prev - following:
            ops.append("enum-removed")
        if following - prev:
            ops.append("enum-added")
        lreq, rreq = (_values(_obj(_obj(item).get("items")), "required") for item in (old, new))
        if rreq - lreq:
            ops.append("item-required")
        if lreq - rreq:
            ops.append("item-optional")
        if _obj(old).get("description") != _obj(new).get("description"):
            ops.append("description-changed")
        constraints = ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems",
                       "exclusiveMinimum", "exclusiveMaximum", "pattern", "multipleOf", "uniqueItems",
                       "minProperties", "maxProperties", "format", "const", "additionalProperties")
        limits = [_json({k: _obj(v)[k] for k in constraints if k in _obj(v)}) for v in (old, new)]
        if limits[0] != limits[1]:
            ops.append("constraint-changed")
        ops.append("schema-changed")
    if not ops or ("operation" in query and query["operation"] not in ops):
        return None
    if ("fromType" in query and query["fromType"] not in x - y
            or "toType" in query and query["toType"] not in y - x):
        return None
    return {"argument": key, "operations": ops, "beforeTypes": sorted(x), "afterTypes": sorted(y),
            "requiredBefore": was, "requiredAfter": now}
