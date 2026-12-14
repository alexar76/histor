"""Event-stream lines split across chunks in every way, and a large single-line tools/list read in linear time."""

from __future__ import annotations

import json
import time

import httpx
import pytest

from histor.mcpclient import McpReader
from tests.conftest import tool

URL = "https://127.0.0.1/mcp"


def sse_chunks(body: dict, result: dict, newline: bytes, size: int) -> list[bytes]:
    message = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result}).encode()
    stream = (b": keep-alive" + newline + b"event: message" + newline + b"id: 7" + newline
              + b"data: " + message + newline + newline)
    return [stream[i : i + size] for i in range(0, len(stream), size)]


def observe(newline: bytes, size: int, tools: list[dict]):
    def handle(request):
        body = json.loads(request.content)
        if body["method"] == "server/discover":
            protocol = body["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"]
            result = {"resultType": "complete", "supportedVersions": [protocol], "capabilities": {"tools": {}},
                      "ttlMs": 0, "cacheScope": "public"}
        else:
            assert body["method"] == "tools/list"
            result = {"resultType": "complete", "tools": tools, "ttlMs": 0, "cacheScope": "public"}
        return httpx.Response(200, content=iter(sse_chunks(body, result, newline, size)),
                              headers={"content-type": "text/event-stream"})

    return McpReader(timeout=5, allow_private=True, transport=httpx.MockTransport(handle)).list_tools(URL)


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"])
@pytest.mark.parametrize("size", [1, 2, 3, 7, 64, 1 << 20])
def test_lines_split_anywhere_across_chunks(newline, size):
    obs = observe(newline, size, [tool("first"), tool("second")])
    assert obs.status == "ok", obs.detail
    assert [t["name"] for t in obs.tools] == ["first", "second"]


def test_large_single_line_in_small_chunks_is_linear():
    # About 2.5 MB of tool definitions on one `data:` line, sent in 512-byte chunks (5,000 chunks). The former
    # byte-by-byte re-scan needed billions of Python steps for this; the find-based scan needs milliseconds.
    tools = [tool(f"t{i}") | {"description": "x" * 2_000} for i in range(1_200)]
    started = time.perf_counter()
    obs = observe(b"\r\n", 512, tools)
    elapsed = time.perf_counter() - started
    assert obs.status == "ok", obs.detail
    assert len(obs.tools) == 1_200
    assert elapsed < 5, elapsed
