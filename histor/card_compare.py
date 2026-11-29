"""A server card's tool list next to the list the server serves, tool by tool (histor.cards).

Both lists are HISTOR's canonical entries (mcp-tool-set-digest/1: name, description, inputSchema,
outputSchema), so equal contract digests mean there is nothing to show. When they differ, this module
says how, in the order the published measurement uses (histor.modelmarket.dev/datasets/
server-cards-vs-served-2026-11-28/): tool names first, then description text, then parameters, then the
cosmetic rest (whitespace, schema annotation keys, an output schema only one side has).

Everything returned is text the publisher wrote, on one side or the other. It is shown as such; nothing
here judges which side is right.
"""

from __future__ import annotations

import re
from typing import Any

# Keys a schema generator adds or a hand-written schema leaves out, without changing what the tool takes.
ANNOTATION_KEYS = frozenset({"$schema", "additionalProperties", "title", "description", "examples", "default"})
MAX_TOOLS_SHOWN = 50      # per-tool detail; the counts cover every tool
MAX_NAMES = 100

SAME, NAMES, DESCRIPTION, PARAMETERS, COSMETIC = "same", "names", "description", "parameters", "cosmetic"


def _index(entries: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(entries, list):
        return {}
    return {e["name"]: e for e in entries if isinstance(e, dict) and isinstance(e.get("name"), str)}


def _squash(text: Any) -> str:
    return re.sub(r"\s+", " ", text if isinstance(text, str) else "").strip()


def _strip(node: Any, keys: frozenset[str]) -> Any:
    if isinstance(node, dict):
        return {k: _strip(v, keys) for k, v in node.items() if k not in keys}
    if isinstance(node, list):
        return [_strip(v, keys) for v in node]
    return node


def _properties(schema: Any) -> dict[str, Any]:
    props = schema.get("properties") if isinstance(schema, dict) else None
    return props if isinstance(props, dict) else {}


def _required(schema: Any) -> list[str]:
    req = schema.get("required") if isinstance(schema, dict) else None
    return sorted(r for r in req if isinstance(r, str)) if isinstance(req, list) else []


def _parameters(card: Any, served: Any) -> dict[str, Any] | None:
    """How two input schemas differ, or None when they are equal."""
    if card == served:
        return None
    if _strip(card, ANNOTATION_KEYS) == _strip(served, ANNOTATION_KEYS):
        return {"annotationsOnly": True}
    cp, sp = _properties(card), _properties(served)
    out: dict[str, Any] = {"annotationsOnly": False,
                           "onlyCard": sorted(set(cp) - set(sp)), "onlyServed": sorted(set(sp) - set(cp)),
                           "changed": sorted(n for n in set(cp) & set(sp)
                                             if _strip(cp[n], ANNOTATION_KEYS) != _strip(sp[n], ANNOTATION_KEYS))}
    if _required(card) != _required(served):
        out["required"] = {"card": _required(card), "served": _required(served)}
    return out


def _tool(card: dict[str, Any], served: dict[str, Any]) -> dict[str, Any] | None:
    """One tool present on both sides: what differs, or None."""
    diff: dict[str, Any] = {"name": card["name"]}
    a, b = card.get("description"), served.get("description")
    if a != b:
        diff["description"] = {"card": a if isinstance(a, str) else None, "served": b if isinstance(b, str) else None,
                               "whitespaceOnly": _squash(a) == _squash(b)}
    params = _parameters(card.get("inputSchema"), served.get("inputSchema"))
    if params is not None:
        diff["parameters"] = params
    oa, ob = card.get("outputSchema"), served.get("outputSchema")
    if oa != ob:
        diff["outputSchema"] = "served-only" if oa is None else "card-only" if ob is None else "differs"
    return diff if len(diff) > 1 else None


def compare(card_entries: Any, served_entries: Any) -> dict[str, Any]:
    """The card's list against the served one. ``class`` is the first that fits: same, names, description,
    parameters, cosmetic; ``tools`` holds the per-tool detail for tools both sides list."""
    card, served = _index(card_entries), _index(served_entries)
    only_card, only_served = sorted(set(card) - set(served)), sorted(set(served) - set(card))
    tools = [d for d in (_tool(card[n], served[n]) for n in sorted(set(card) & set(served))) if d]
    descriptions = sum(1 for d in tools if "description" in d and not d["description"]["whitespaceOnly"])
    parameters = sum(1 for d in tools if "parameters" in d and not d["parameters"]["annotationsOnly"])
    if only_card or only_served:
        kind = NAMES
    elif descriptions:
        kind = DESCRIPTION
    elif parameters:
        kind = PARAMETERS
    elif tools:
        kind = COSMETIC
    else:
        kind = SAME
    return {
        "class": kind,
        "cardTools": len(card), "servedTools": len(served),
        "onlyCard": only_card[:MAX_NAMES], "onlyServed": only_served[:MAX_NAMES],
        "counts": {"onlyCard": len(only_card), "onlyServed": len(only_served), "toolsDiffering": len(tools),
                   "descriptions": descriptions, "parameters": parameters,
                   "outputSchemas": sum(1 for d in tools if "outputSchema" in d)},
        # Substantive differences first, then the rest, each by name.
        "tools": sorted(tools, key=lambda d: (
            0 if "description" in d and not d["description"]["whitespaceOnly"] else
            1 if "parameters" in d and not d["parameters"]["annotationsOnly"] else 2, d["name"]))[:MAX_TOOLS_SHOWN],
    }
