"""Join publisher-declared MCP counterparts to existing vet402 purchase records."""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from threading import Event
from typing import Any

import httpx

from histor.untrusted import loads_limited

_PUBLISHER = "https://modelmarket.dev"
_OPENAPI_URL = f"{_PUBLISHER}/x402/openapi.json"
_VET402_CHECK = "https://vet402.com/api/v1/check"
_RECORD_URL = re.compile(r"https://vet402\.com/observatory/e/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_PAID_PATH = re.compile(r"/x402/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+")
_MAX_JSON_BYTES = 2 * 1024 * 1024
log = logging.getLogger("histor")


def _read_json(client: httpx.Client, url: str, **kwargs: Any) -> dict[str, Any]:
    body = bytearray()
    with client.stream("GET", url, follow_redirects=False, **kwargs) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(chunk_size=16_384):
            if len(body) + len(chunk) > _MAX_JSON_BYTES:
                raise ValueError("delivery metadata exceeds response limit")
            body.extend(chunk)
    data = loads_limited(bytes(body))
    if not isinstance(data, dict):
        raise ValueError("delivery metadata is not an object")
    return data


def _bindings(document: dict[str, Any]) -> dict[tuple[str, str], set[tuple[str, str]]]:
    """Use the publisher's explicit endpoint and tool names, with the path and method of each operation."""
    servers = document.get("servers")
    if not isinstance(servers, list) or not any(
        isinstance(server, dict) and server.get("url") in (_PUBLISHER, _PUBLISHER + "/") for server in servers
    ):
        raise ValueError("publisher OpenAPI does not declare the ModelMarket origin")
    paths = document.get("paths")
    if not isinstance(paths, dict):
        raise ValueError("publisher OpenAPI has no paths object")
    paired: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for path, operations in paths.items():
        if not _PAID_PATH.fullmatch(path) or not isinstance(operations, dict):
            continue
        for method in ("GET", "POST"):
            operation = operations.get(method.lower())
            if not isinstance(operation, dict):
                continue
            tools = operation.get("x-modelmarket-mcp-tools")
            if not isinstance(tools, list):
                continue
            names = {(tool["endpoint"], tool["tool"]) for tool in tools if isinstance(tool, dict)
                     and isinstance(tool.get("endpoint"), str) and isinstance(tool.get("tool"), str)}
            if names:
                paired[(_PUBLISHER + path, method)] = names
    return paired


def _record_url(data: dict[str, Any], url: str, method: str) -> str | None:
    record = data.get("record_url")
    purchases = data.get("l1_purchases")
    if (data.get("canonical_url") == url and data.get("method") == method
            and data.get("not_in_catalog") is False and data.get("truncated") is False
            and isinstance(purchases, list) and purchases
            and isinstance(record, str) and _RECORD_URL.fullmatch(record)):
        return record
    return None


class DeliveryLinks:
    """Refresh independently of requests and keep the last verified record through a transient outage."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], str] = {}
        self._links: dict[str, dict[str, list[dict[str, str]]]] = {}

    def refresh(self, client: httpx.Client, *, stop: Event | None = None) -> bool:
        try:
            bindings = _bindings(_read_json(client, _OPENAPI_URL))
        except (httpx.HTTPError, ValueError) as error:
            log.warning("delivery links: could not read publisher OpenAPI: %s", error)
            return False

        failed = 0
        records: dict[tuple[str, str], str] = {}
        links: dict[str, dict[str, list[dict[str, str]]]] = defaultdict(dict)
        for index, ((url, method), tools) in enumerate(sorted(bindings.items())):
            # vet402 shares a 60/minute limit across keyless checks and resolves.
            if stop is not None and stop.wait(1.1 if index else 0):
                return False
            try:
                evidence = _read_json(client, _VET402_CHECK, params={"url": url, "method": method})
                record = _record_url(evidence, url, method)
            except (httpx.HTTPError, ValueError):
                failed += 1
                record = self._records.get((url, method))
            if record:
                records[(url, method)] = record
                for endpoint, tool in tools:
                    links[endpoint].setdefault(tool, []).append({
                        "tool": tool, "provider": "vet402", "method": method, "url": url, "recordUrl": record,
                    })

        self._records = records
        self._links = links
        if failed:
            log.warning("delivery links: vet402 lookup failed for %d route(s)", failed)
        return not failed

    def worker(self, stop: Event) -> None:
        with httpx.Client(timeout=5.0) as client:
            while not stop.is_set():
                refreshed = self.refresh(client, stop=stop)
                if stop.wait(3600 if refreshed else 300):
                    return

    def decorate(self, changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Attach links to public responses while leaving observations and proofs intact."""
        snapshot = self._links
        result = []
        for change in changes:
            paired = snapshot.get(change["endpoint"])
            if not paired:
                result.append(change)
                continue
            summary = change["summary"]
            changed = set(summary["added"]) | {tool["tool"] for tool in summary["modified"]}
            links = [link for tool in sorted(changed) for link in paired.get(tool, ())]
            result.append({**change, "deliveryLinks": links} if links else change)
        return result
