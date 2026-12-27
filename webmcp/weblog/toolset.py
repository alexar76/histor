"""One site's tools in one canonical form, and its digest (``webmcp-tool-set/1``).

A tool keeps the members an agent acts on: name, title, description, inputSchema, outputSchema, annotations,
``form`` (declared by an HTML form; ``autosubmit`` means the browser sends it without a click) and ``frame``
(the host of the frame, when it is not the page's own). Tools are sorted by name, then by their bytes; the digest is
SHA-256 over the RFC 8785 form of that list. The host of the script that registered a tool is kept in the reading
but not in the digest: a CDN rename is not a change of the tool.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from histor.subject import canonical_tool_bytes, deeper_than, utf16_sort_key

MEMBERS = ("name", "title", "description", "inputSchema", "outputSchema", "annotations", "form", "frame")
MAX_TOOLS = 1000
MAX_BYTES = 2_000_000


class BadToolSet(ValueError):
    """The page gave something that has no canonical form; the reading says so and changes nothing."""


def _clean(value: Any) -> Any:
    """Lone surrogates have no UTF-8 form; a page may still send them."""
    if isinstance(value, str):
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {_clean(k): _clean(v) for k, v in value.items()}
    return value


def canonical(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The first registration of a name in a frame counts, as in the browser, which refuses the second."""
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for tool in tools:
        if not isinstance(tool, dict) or not isinstance(tool.get("name"), str):
            raise BadToolSet("a tool without a name")
        if deeper_than(tool, 1, 64):
            raise BadToolSet("a schema nested deeper than 64 levels")
        row = {k: _clean(tool[k]) for k in MEMBERS if tool.get(k) is not None}
        row["description"] = str(row.get("description", ""))
        seen.setdefault((str(row.get("frame", "")), row["name"]), row)
    if len(seen) > MAX_TOOLS:
        raise BadToolSet(f"more than {MAX_TOOLS} tools")
    try:
        return sorted(seen.values(), key=lambda t: (utf16_sort_key(t["name"]), canonical_tool_bytes(t)))
    except Exception as exc:  # a number or key with no canonical form
        raise BadToolSet(f"no canonical form: {type(exc).__name__}") from exc


def to_bytes(tools: list[dict[str, Any]]) -> bytes:
    data = canonical_tool_bytes(canonical(tools))
    if len(data) > MAX_BYTES:
        raise BadToolSet(f"more than {MAX_BYTES} bytes of tools")
    return data


def digest_bytes(data: bytes) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")


def digest(tools: list[dict[str, Any]]) -> str:
    return digest_bytes(to_bytes(tools))


def hex_name(sri: str) -> str:
    return base64.b64decode(sri.removeprefix("sha256-"), validate=True).hex()


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
