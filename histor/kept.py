"""A value that takes seconds to make and may be a few hours old.

The first caller waits while it is made, and callers that arrive meanwhile wait for the same making. After
that nobody waits: an old value is returned at once and one background thread makes the next. A making that
fails keeps the old value and is tried again on a later call.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)


class Kept:
    def __init__(self, name: str, ttl_s: float, make: Callable[[], Any], *, retry_s: float = 60.0) -> None:
        self.name, self._ttl, self._retry, self._make = name, ttl_s, retry_s, make
        self._state = threading.Lock()
        self._making = threading.Lock()     # held by the one thread that makes a value
        self._made_at: float | None = None
        self._tried_at = float("-inf")
        self._value: Any = None

    def get(self) -> Any:
        with self._state:
            made_at, value = self._made_at, self._value
        if made_at is None:
            with self._making:
                with self._state:
                    if self._made_at is not None:
                        return self._value
                return self._refresh()
        if time.monotonic() - made_at >= self._ttl:
            self.refresh_in_background()
        return value

    def refresh_in_background(self) -> bool:
        """Start making the next value unless one is being made or the last attempt is recent. True if started."""
        if not self._making.acquire(blocking=False):
            return False
        if time.monotonic() - self._tried_at < self._retry:
            self._making.release()
            return False
        self._tried_at = time.monotonic()

        def run() -> None:
            try:
                self._refresh()
            except Exception:  # noqa: BLE001 - the old value stays; the next call after retry_s tries again
                log.exception("kept value %s was not refreshed", self.name)
            finally:
                self._making.release()
        threading.Thread(target=run, name=f"histor-kept-{self.name}", daemon=True).start()
        return True

    def _refresh(self) -> Any:
        value = self._make()
        with self._state:
            self._made_at, self._value = time.monotonic(), value
        return value
