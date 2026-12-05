"""External x402 delivery records for explicitly paired MCP tools."""

from __future__ import annotations

from typing import Any

# The security MCP profile and the x402 routes call the same named services
# (okx-a2mcp/src/mcp/profiles.js and okx-a2mcp/src/x402.js). The observatory
# IDs come from vet402's exact URL + method lookups. A host or a tool name
# alone is never enough to associate a different publisher's route.
_ROUTES = {
    ("dev.modelmarket/mcp-security", "https://modelmarket.dev/tools/mcp/security"): {
        "histor_check": ("histor-check", "9b20da03-8a1d-4d72-905a-2ae5bd9b54c4"),
        "warden_scan": ("warden-scan", "704f9235-b57e-4ece-9cb9-2cab488533b4"),
    },
}


def with_delivery_links(change: dict[str, Any]) -> dict[str, Any]:
    """Decorate a public API response without changing the observation or its proof."""
    routes = _ROUTES.get((change["name"], change["endpoint"]))
    if not routes:
        return change
    summary = change["summary"]
    changed = set(summary["added"]) | {tool["tool"] for tool in summary["modified"]}
    links = [
        {"tool": tool, "provider": "vet402", "method": "POST",
         "url": f"https://modelmarket.dev/x402/{route}",
         "recordUrl": f"https://vet402.com/observatory/e/{record}"}
        for tool, (route, record) in routes.items() if tool in changed
    ]
    return {**change, "deliveryLinks": links} if links else change
