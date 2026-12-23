"""``histor.baseline/v1`` — one signed file a client compares tool definitions with, without asking HISTOR anything.

A gateway that pins tool definitions trusts the first list it sees. ``/api/v1/check`` tells it whether that list is the
one HISTOR observes, but the question names the server, so HISTOR learns what the caller runs. This file answers the
same question on the caller's own machine: everybody downloads the same bytes.

The file is gzip JSON Lines:

    line 1     the header, signed with the log's key (``sign_document``: Ed25519 over RFC 8785). It carries
               ``rows`` (how many follow), ``rowsBytes`` and ``rowsSha256`` (over the bytes after the first
               newline, uncompressed), ``createdAt`` and the signed tree head the log had then.
    line 2…    one server or package each, ordered by endpoint:
               endpoint        the remote URL as the registry has it, or ``npm:<name>`` / ``pypi:<name>``
               id, name        HISTOR's target id and the registry name
               toolSetDigest   the MTL/1 digest of the tool set HISTOR last read
               toolCount, firstPinned, unchangedSince, lastObserved, changes
               earlier         digests of other sets HISTOR read there before, newest first
               log             "predecessor" where the reading is the log's before the switch of 2026-12-20: this
                               log has not read the endpoint yet (remote servers: for 30 days only)
               otherRevision   digest of the set listed after ``initialize``, where that is another one than
                               the MCP 2026-07-28 list the log holds

A row exists only where HISTOR has read a tool set with a digest. A server that is absent was not listed, wants a
sign-in, did not answer, or was left out at its operator's request: absence says nothing about the server.

This module writes it, beside the live service and read-only, once a day (deploy/baseline.sh). Two readers verify and
compare: ``clients/python/histor_baseline.py`` (published next to the file) and ``warden scan --histor-offline``.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from histor import lineage_view
from histor.db import Tx
from histor.logbook import sign_document
from histor.registry import OPT_OUT, load_opt_out, opted_out
from histor.store import Store

BASELINE_TYPE = "histor.baseline/v1"

# The row /check would pick for an endpoint several registry names share: the listed one that sorts first, in the
# database's own order (Store.targets_by).
_TARGETS = """
SELECT * FROM (
  SELECT id, name, endpoint, skip_reason, current_subject, current_toolset, current_count, first_pinned, unchanged_since, last_ok, changes,
         ROW_NUMBER() OVER (PARTITION BY endpoint ORDER BY name) AS pick
  FROM targets WHERE delisted = 0
) AS listed WHERE pick = 1
"""


def _rows(tx: Tx, opt_out: tuple[str, ...], now: str) -> Iterator[dict[str, Any]]:
    earlier: dict[str, list[str]] = {}
    for c in tx.execute("SELECT target_id, from_toolset, to_toolset FROM changes ORDER BY id DESC"):
        earlier.setdefault(c["target_id"], []).extend(d for d in (c["to_toolset"], c["from_toolset"]) if d)
    before = {r["target_id"]: r for r in tx.execute("SELECT * FROM predecessor_servers")}
    other = {r["target_id"]: r["toolset"] for r in tx.execute(
        "SELECT target_id, toolset FROM revision_readings WHERE status = 'ok' AND toolset IS NOT NULL "
        "AND toolset <> beside_toolset")}
    for t in sorted(tx.execute(_TARGETS), key=lambda r: r["endpoint"]):
        if t["skip_reason"] == OPT_OUT or opted_out(t["endpoint"], opt_out):
            continue
        p = before.get(t["id"])
        old = lineage_view.carried(t, p, now)
        t = old or t
        if not t["current_toolset"]:
            continue
        seen = [*earlier.get(t["id"], []), *([p["toolset"]] if p and p.get("toolset") else [])]
        past = [d for d in dict.fromkeys(seen) if d != t["current_toolset"]]
        whole = old or lineage_view.merged(t, p)
        row = {
            "endpoint": t["endpoint"], "id": t["id"], "name": t["name"], "toolSetDigest": t["current_toolset"],
            "toolCount": t["current_count"], "firstPinned": whole["first_pinned"],
            "unchangedSince": whole["unchanged_since"], "lastObserved": t["last_ok"], "changes": whole["changes"],
        }
        if old:
            row["log"] = "predecessor"
        if past:
            row["earlier"] = past
        if other.get(t["id"]) not in (None, t["current_toolset"]):
            row["otherRevision"] = other[t["id"]]
        yield row


def write(store: Store, key: Any, path: Path, *, opt_out: tuple[str, ...] = (), now: str | None = None) -> dict[str, Any]:
    """Write the baseline to *path* (replaced in one step) and return its signed header."""
    now = now or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with store.db.read() as tx:
        # One database snapshot: remote polling goes on while this reads.
        tx.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                   if tx.backend_type == "postgresql" else "BEGIN")
        head = tx.one("SELECT body FROM sths ORDER BY tree_size DESC LIMIT 1")
        lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
                 for r in _rows(tx, opt_out, now)]
    body = b"".join(lines)
    header = sign_document(key, {
        "type": BASELINE_TYPE, "log": key.did,
        "createdAt": now,
        "digest": "MTL/1 tool-set digest (sha256-<base64>)",
        "rows": len(lines), "rowsBytes": len(body), "rowsSha256": hashlib.sha256(body).hexdigest(),
        "treeHead": json.loads(head["body"]) if head else None,
        "license": "CC-BY-4.0", "source": "https://histor.modelmarket.dev",
        "documentation": "https://histor.modelmarket.dev/datasets/baseline/",
    })
    partial = path.with_name(f"{path.name}.partial-{os.getpid()}")
    try:
        with partial.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as gz:
            gz.write(json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
            gz.write(body)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)
    return header


def main(argv: list[str]) -> int:
    """``python -m histor.baseline FILE`` beside the service: the database read-only, the log's key to sign."""
    from histor.config import load_settings
    from histor.dataset import open_readonly

    if len(argv) != 1:
        print("usage: python -m histor.baseline FILE", file=sys.stderr)
        return 2
    settings = load_settings()
    store, key, backend = open_readonly(settings)
    try:
        header = write(store, key, Path(argv[0]), opt_out=load_opt_out(settings.opt_out, settings.opt_out_path))
    finally:
        backend.close()
    print(json.dumps({k: header[k] for k in ("createdAt", "rows", "rowsBytes")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
