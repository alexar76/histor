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
               annotationsDigest
                               the digest of the tools' ``annotations`` in that set (``histor.extras.annotations_digest``:
                               SHA-256 over the RFC 8785 text of ``{"tools": {name: {"annotations": …}}}`` for the
                               tools that carry the member), ``null`` when no tool carries one. The tool-set digest
                               does not cover ``readOnlyHint`` and the other hints; this does. Absent when the log
                               has no record of them: a reading taken over from the predecessor log, or a set too
                               large to keep whole.
               earlier         digests of other sets HISTOR read there before, newest first
               log             "predecessor" where the reading is the log's before the switch of 2026-12-20: this
                               log has not read the endpoint yet (remote servers: for 30 days only)
               observers       other public observers (slugs, see ``observers`` in the header) whose newest reading of
                               the endpoint is this same set
               observersOther  {slug: digest} of those whose newest reading, made since ``unchangedSince``, is another
                               set: the server changed after HISTOR's last read, or answers them differently
               pins            ["mcp<2"]: a fresh install of the package does not start, and the set was read with this
                               dependency held back (histor/pinned_run.py). The log has no entry for that reading, so
                               the row has no firstPinned, unchangedSince or changes
               otherRevision   digest of the set listed after ``initialize``, where that is another one than
                               the MCP 2026-07-28 list the log holds

A row exists only where HISTOR has read a tool set with a digest. A server that is absent was not listed, wants a
sign-in, did not answer, or was left out at its operator's request: absence says nothing about the server.

The observers are run by other people on their own machines and publish every digest they read; the daily cross-check
(``histor/peers.py``) keeps those files under /datasets/peers/. The header names the files used, with their SHA-256.
HISTOR signs that the files said so, not that the observers read the servers. A row without ``observers`` was not
read by them in the last ``OBSERVED_DAYS`` days, or not as this set; it is no sign of anything wrong.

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
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from histor import digest_xcheck as dx
from histor import extras, lineage_view, pinned_run
from histor.db import Tx
from histor.logbook import sign_document
from histor.registry import OPT_OUT, load_opt_out, opted_out
from histor.store import Store

BASELINE_TYPE = "histor.baseline/v1"
ANNOTATIONS = ('SHA-256 (sha256-<base64>) over the RFC 8785 text of {"tools":{<name>:{"annotations":<value>}}} for the tools '
               "that carry annotations; null when none does; absent when not recorded")

OBSERVED_DAYS = 7           # an observer's older reading does not count
OBSERVERS = ("Observers run by others whose published digests were compared with the rows. In a row, observers names those "
             "whose newest reading of the endpoint is toolSetDigest; observersOther maps those whose newest reading since "
             "unchangedSince is another set to its digest. HISTOR vouches for the files' content, not for the readings.")

# The row /check would pick for an endpoint several registry names share: the listed one that sorts first, in the
# database's own order (Store.targets_by).
_TARGETS = """
SELECT * FROM (
  SELECT id, name, endpoint, skip_reason, current_subject, current_toolset, current_extras, current_count, first_pinned, unchanged_since, last_ok, changes,
         ROW_NUMBER() OVER (PARTITION BY endpoint ORDER BY name) AS pick
  FROM targets WHERE delisted = 0
) AS listed WHERE pick = 1
"""


_BODIES_AT_ONCE = 400       # extras bodies read per query: about a megabyte on the production log


def _annotations(tx: Tx) -> dict[str, str | None]:
    """``{extras digest: annotations digest}`` for the extras the listed targets have now; ``""`` (a set read with
    no extra member at all) maps to None. A digest that is missing here has a body that cannot say."""
    wanted = [r["current_extras"] for r in tx.execute(
        "SELECT DISTINCT current_extras FROM targets WHERE delisted = 0 AND current_extras IS NOT NULL AND current_extras <> ''")]
    out: dict[str, str | None] = {"": None}
    for start in range(0, len(wanted), _BODIES_AT_ONCE):
        part = wanted[start:start + _BODIES_AT_ONCE]
        marks = ",".join("?" * len(part))
        for blob in tx.execute(f"SELECT digest, body FROM blobs WHERE kind = 'toolextras' AND digest IN ({marks})", part):  # noqa: S608 - only question marks are formatted in
            try:
                out[blob["digest"]] = extras.annotations_digest(json.loads(blob["body"]))
            except ValueError:
                continue
    return out


def observed_by_others(peers: Path | None, now: str) -> tuple[list[dict[str, Any]], dict[str, dict[str, tuple[datetime, str]]]]:
    """The published digests of the observers HISTOR is cross-checked with, from *peers* (the tree ``histor/peers.py``
    writes): ``(observers for the header, {slug: {endpoint: (read_at, digest)}})``, the newest reading per endpoint.
    A file that cannot be read leaves its observer out; it never stops the baseline."""
    at = dx.parse_time(now)
    listed: list[dict[str, Any]] = []
    readings: dict[str, dict[str, tuple[datetime, str]]] = {}
    try:
        entries = json.loads((peers / "index.json").read_bytes())["peers"] if peers and at else []
    except (OSError, ValueError, KeyError, TypeError):
        entries = []
    for peer in entries:
        if peer.get("method") != "digest" or not peer.get("last_day"):
            continue
        slug, newest, files = peer["slug"], {}, []
        for path in sorted((peers / slug / peer["last_day"]).glob("*.input.*")):
            try:
                data = path.read_bytes()
                rows = dx.read_rows(data.decode("utf-8"))
            except (OSError, ValueError):
                continue
            files.append({"path": f"/datasets/peers/{slug}/{peer['last_day']}/{path.name}", "sha256": hashlib.sha256(data).hexdigest()})
            for row in rows:
                endpoint, digest = dx._pick(row, "endpoint"), dx.normalise_digest(dx._pick(row, "digest"))
                read_at = dx.parse_time(dx._pick(row, "read_at"))
                # "earlier": CrawlCheck's list before a change, perhaps read at another address.
                if (not isinstance(endpoint, str) or not digest or not read_at or row.get("earlier")
                        or not at - timedelta(days=OBSERVED_DAYS) <= read_at <= at):
                    continue
                if endpoint not in newest or newest[endpoint][0] < read_at:
                    newest[endpoint] = (read_at, digest)
        if newest:
            readings[slug] = newest
            listed.append({"slug": slug, "name": peer.get("name"), "page": peer.get("page"), "files": files})
    return listed, readings


def _rows(tx: Tx, opt_out: tuple[str, ...], now: str,
          readings: dict[str, dict[str, tuple[datetime, str]]]) -> Iterator[dict[str, Any]]:
    annotations = _annotations(tx)
    earlier: dict[str, list[str]] = {}
    for c in tx.execute("SELECT target_id, from_toolset, to_toolset FROM changes ORDER BY id DESC"):
        earlier.setdefault(c["target_id"], []).extend(d for d in (c["to_toolset"], c["from_toolset"]) if d)
    before = {r["target_id"]: r for r in tx.execute("SELECT * FROM predecessor_servers")}
    other = {r["target_id"]: r["toolset"] for r in tx.execute(
        "SELECT target_id, toolset FROM revision_readings WHERE status = 'ok' AND toolset IS NOT NULL "
        "AND toolset <> beside_toolset")}
    # Read apart from _TARGETS: package_signals of every package would be hundreds of megabytes.
    held_back = {r["id"]: found for r in tx.execute(
        "SELECT id, current_toolset, current_subject, package_signals FROM targets WHERE delisted = 0 "
        "AND current_toolset IS NULL AND package_signals LIKE ?", ('%"legacy"%',)) if (found := pinned_run.reading(r))}
    for t in sorted(tx.execute(_TARGETS), key=lambda r: r["endpoint"]):
        if t["skip_reason"] == OPT_OUT or opted_out(t["endpoint"], opt_out):
            continue
        p = before.get(t["id"])
        old = lineage_view.carried(t, p, now)
        t = old or t
        if not t["current_toolset"]:
            if t["id"] in held_back:
                yield {"endpoint": t["endpoint"], "id": t["id"], "name": t["name"], **held_back[t["id"]]}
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
        elif t.get("current_extras") in annotations:
            row["annotationsDigest"] = annotations[t["current_extras"]]
        if past:
            row["earlier"] = past
        if other.get(t["id"]) not in (None, t["current_toolset"]):
            row["otherRevision"] = other[t["id"]]
        theirs = {slug: newest[t["endpoint"]] for slug, newest in readings.items() if t["endpoint"] in newest}
        same = [slug for slug, (_, digest) in theirs.items() if digest == t["current_toolset"]]
        since = dx.parse_time(row["unchangedSince"])
        differ = {slug: digest for slug, (read_at, digest) in theirs.items()
                  if digest != t["current_toolset"] and since and read_at >= since}
        if same:
            row["observers"] = same
        if differ:
            row["observersOther"] = differ
        yield row


def write(store: Store, key: Any, path: Path, *, opt_out: tuple[str, ...] = (), now: str | None = None,
          peers: Path | None = None) -> dict[str, Any]:
    """Write the baseline to *path* (replaced in one step) and return its signed header. *peers*: the published
    cross-checks (/datasets/peers/), for the rows' ``observers``."""
    now = now or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    observers, readings = observed_by_others(peers, now)
    with store.db.read() as tx:
        # One database snapshot: remote polling goes on while this reads.
        tx.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                   if tx.backend_type == "postgresql" else "BEGIN")
        head = tx.one("SELECT body FROM sths ORDER BY tree_size DESC LIMIT 1")
        lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
                 for r in _rows(tx, opt_out, now, readings)]
    body = b"".join(lines)
    header = sign_document(key, {
        "type": BASELINE_TYPE, "log": key.did,
        "createdAt": now,
        "digest": "MTL/1 tool-set digest (sha256-<base64>)",
        "annotationsDigest": ANNOTATIONS,
        **({"observers": observers, "observersRule": OBSERVERS} if observers else {}),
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
    """``python -m histor.baseline FILE`` beside the service: the database read-only, the log's key to sign.
    ``HISTOR_PEERS_DIR`` names the published cross-checks."""
    from histor.config import load_settings
    from histor.dataset import open_readonly

    if len(argv) != 1:
        print("usage: python -m histor.baseline FILE", file=sys.stderr)
        return 2
    settings = load_settings()
    store, key, backend = open_readonly(settings)
    try:
        header = write(store, key, Path(argv[0]), opt_out=load_opt_out(settings.opt_out, settings.opt_out_path),
                       peers=Path(os.environ["HISTOR_PEERS_DIR"]) if os.environ.get("HISTOR_PEERS_DIR") else None)
    finally:
        backend.close()
    print(json.dumps({**{k: header[k] for k in ("createdAt", "rows", "rowsBytes")},
                      "observers": [o["slug"] for o in header.get("observers", ())]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
