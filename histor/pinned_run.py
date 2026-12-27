"""A package read with a dependency held back: the tool set of its second run, as /check and the baseline give it.

``mcp`` 2.0.0 (28 July 2026) renamed what servers written for the 1.x SDK import. A PyPI package that asks for ``mcp``
with no upper bound installs 2.x today and exits before it answers. The crawl runs it once more with pip held to
``mcp<2`` and keeps that run beside the record (``package_signals["legacy"]``, histor.crawler): a fresh install still
fails, so no label is issued and the target has no current tool set.

A client that has such a package running has the old dependency too, and the list it holds is the one this run read.
So where HISTOR has no other reading, the comparison is with this one, and it is always named as such: ``pins`` says
what was held back. It has no ``firstPinned`` or ``unchangedSince``, because the log has no entry for it.
"""

from __future__ import annotations

import json
from typing import Any


def reading(t: dict[str, Any]) -> dict[str, Any] | None:
    """The second run's tool set for *t* (a ``targets`` row), or None when there is none or the log has its own."""
    if t.get("current_toolset") or t.get("current_subject") or '"legacy"' not in (t.get("package_signals") or ""):
        return None
    try:
        run = json.loads(t["package_signals"]).get("legacy")
    except (ValueError, AttributeError):
        return None
    if not isinstance(run, dict) or run.get("status") != "ok" or not run.get("toolSetDigest"):
        return None
    pins = (run.get("supplied") or {}).get("pins")
    if not pins:
        return None
    return {"toolSetDigest": run["toolSetDigest"], "toolCount": run.get("toolCount"),
            "lastObserved": run.get("observedAt"), "pins": list(pins)}
