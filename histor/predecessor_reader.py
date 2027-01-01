"""Read the predecessor log's record of a server, for a successor that serves the whole history (histor-tlog/2 §3.4).

Log v2 took over histor.modelmarket.dev on 2026-12-20; the original log is frozen and stays readable under ``/log/``.
A server's record on v2 (``GET /api/v1/servers/{id}``) includes the original's timeline and changes, each row marked
with the log it comes from, so a client needs no second request (owner, 2026-12-22). The original appends nothing
more, so an answer is kept for as long as the process runs; a failed read is retried after a few minutes, and the
record is then served with this log's rows only and says so.
"""

from __future__ import annotations

import json
import threading
import time
import zlib
from collections import OrderedDict
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

FAILED_RETRY_S = 300.0
KEEP = 4096
# A record is up to 1.2 MB of JSON and several times that as Python objects. Kept as objects and bounded by their number
# only, they took log v2 to its 3 GiB memory limit within 27 hours (2026-12-23), so they are kept compressed, by size.
KEEP_BYTES = 64 * 1024 * 1024
TIMEOUT_S = 4.0

_MISSING = object()


class PredecessorReader:
    def __init__(self, base: str, fetch: Callable[[str], Any] | None = None, *, keep: int = KEEP,
                 keep_bytes: int = KEEP_BYTES, clock: Callable[[], float] = time.monotonic) -> None:
        self.base = base.rstrip("/")
        self._fetch = fetch or _http_fetch
        self._keep = keep
        self._keep_bytes = keep_bytes
        self._bytes = 0
        self._clock = clock
        self._cache: OrderedDict[tuple[str, str], bytes | None] = OrderedDict()
        self._failed: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def record(self, target_id: str, at: str | None = None) -> dict[str, Any] | None:
        """The predecessor's record (``at``: its timeline around that moment), or None when it has none or the read
        failed. Raises nothing."""
        if not self.base:
            return None
        url = f"{self.base}/api/v1/servers/{quote(target_id, safe='')}" + (f"?at={quote(at, safe='')}" if at else "")
        return self._cached((target_id, at or ""), url)

    def changes_before(self, target_id: str, cursor: int, *, public_base: str) -> list[dict] | None:
        """Continue a frozen cursor. On the shared deployment nginx routes 1–6 digit cursors to v1."""
        if not self.base or type(cursor) is not int or cursor < 1:
            return None
        base = self.base
        if base == public_base.rstrip("/") + "/log":
            if cursor >= 1_000_000:
                return None
            base = public_base.rstrip("/")
        url = f"{base}/api/v1/changes?watch={quote(target_id, safe='')}&before={cursor}&limit=20"
        page = self._cached((target_id, f"before={cursor}"), url)
        rows = (page or {}).get("changes")
        if not isinstance(rows, list) or len(rows) > 20:
            return None
        for row in rows:
            if (not isinstance(row, dict) or type(row.get("id")) is not int or not 0 < row["id"] < cursor
                    or row.get("target_id") != target_id or not isinstance(row.get("observed_at"), str)
                    or not {"from_toolset", "to_toolset"} <= row.keys()):
                return None
            cursor = row["id"]
        return rows

    def _cached(self, key: tuple[str, str], url: str) -> dict | None:
        with self._lock:
            hit = self._cache.get(key, _MISSING)
            if hit is not _MISSING:
                self._cache.move_to_end(key)
            elif self._failed.get(key, 0.0) > self._clock():
                return None
        if hit is not _MISSING:
            return None if hit is None else json.loads(zlib.decompress(hit))
        try:
            body = self._fetch(url)
        except Exception:  # noqa: BLE001 - any failure means "serve without it", never an error page
            with self._lock:
                self._failed[key] = self._clock() + FAILED_RETRY_S
            return None
        value = body if isinstance(body, dict) else None
        packed = None if value is None else zlib.compress(json.dumps(value, ensure_ascii=False).encode("utf-8"))
        with self._lock:
            self._bytes += len(packed or b"") - len(self._cache.get(key) or b"")
            self._cache[key] = packed
            self._cache.move_to_end(key)
            while len(self._cache) > self._keep or self._bytes > self._keep_bytes:
                self._bytes -= len(self._cache.popitem(last=False)[1] or b"")
            self._failed.pop(key, None)
        return value


def _http_fetch(url: str) -> Any:
    import httpx

    from histor.mcpclient import USER_AGENT

    deadline = time.monotonic() + TIMEOUT_S
    with httpx.stream("GET", url, timeout=TIMEOUT_S, headers={"accept": "application/json", "user-agent": USER_AGENT},
                      follow_redirects=False) as response:
        if response.status_code == 404:
            return None
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_bytes(65536):
            if time.monotonic() > deadline or len(data) + len(chunk) > 8 * 1024 * 1024:
                raise ValueError("archive response exceeded budget")
            data.extend(chunk)
        return json.loads(data)


def marked(rows: list[Any], log: str | None) -> list[dict[str, Any]]:
    """Rows as dicts with the log they come from (``log``: the log's origin)."""
    return [{**r, "log": log} for r in rows if isinstance(r, dict)]
