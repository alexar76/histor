"""The log: append-only entries, a Merkle tree over them, one signed checkpoint a day.

Everything is a file. ``entries.jsonl`` holds the leaves, one RFC 8785 document a line, and all state is what a
replay of it gives; ``sets/<sha256>.json`` holds each tool set once, byte for byte what was digested; ``readings/`` holds
the daily files, unchanged days included. Leaves:

    tools     a site's tool set, when first seen or changed (seen in two page loads of the same day)
    no-tools  a site that had tools opened without any on three reading days in a row
    day       the digest of that day's readings file, with its counts; the last leaf of the day

The head is a C2SP checkpoint under the origin ``histor.modelmarket.dev/web``, served with its tiles
(c2sp.org/tlog-tiles), so a witness or a monitor needs nothing of ours to follow it.
"""

from __future__ import annotations

import gzip
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from awr import canonicalize

from histor import merkle
from histor.checkpoint import LOG_KEY_TYPE, sign_checkpoint, vkey
from histor.keys import KeyMismatch, issuer_key, read_head_marker, write_head_marker
from histor.tiles import TILE_HEIGHT, TILE_WIDTH, tile_path
from weblog import ORIGIN
from weblog.toolset import digest_bytes, hex_name, to_bytes

TOOLS, NONE, DAY = "histor-web/1 tools", "histor-web/1 no-tools", "histor-web/1 day"
GONE_AFTER = 3
LOST_SHARE, LOST_MIN = 0.15, 10
MAX_READINGS = 400_000_000
_SITE = re.compile(r"^[a-z0-9_](?:[a-z0-9._-]{0,251}[a-z0-9])?$")
_DATE = re.compile(r"^20\d\d-[01]\d-[0-3]\d$")
_TIME = re.compile(r"^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


class Refused(ValueError):
    """The readings file is not what it must be. Nothing is written."""


@dataclass
class Book:
    root: Path
    entries: list[dict[str, Any]] = field(default_factory=list)
    leaves: list[bytes] = field(default_factory=list)
    nodes: dict[tuple[int, int], bytes] = field(default_factory=dict)

    @classmethod
    def open(cls, root: Path) -> Book:
        book = cls(root)
        path = root / "entries.jsonl"
        for line in path.read_bytes().splitlines() if path.exists() else []:
            entry = json.loads(line)
            if canonicalize(entry) != line:
                raise RuntimeError(f"entry {len(book.leaves)} of {path} is not in canonical form")
            book._add(entry, line)
        marker = read_head_marker(root / "key" / "head.json")
        if marker and (int(marker["treeSize"]) > book.size or book.root_at(int(marker["treeSize"])).hex() != marker["rootHash"]):
            raise KeyMismatch(f"{path} does not contain the history this key has signed ({marker['treeSize']} entries)")
        return book

    @property
    def size(self) -> int:
        return len(self.leaves)

    def node(self, level: int, index: int) -> bytes:
        return self.nodes[(level, index)]

    def root_at(self, size: int) -> bytes:
        return merkle.tree_root(size, self.node)

    def _add(self, entry: dict[str, Any], data: bytes) -> None:
        if len(data) > 0xFFFF:
            raise RuntimeError("an entry is longer than a tile bundle can carry")
        index = self.size
        for level, at, value in merkle.appended_nodes(index, merkle.leaf_hash(data), self.node):
            self.nodes[(level, at)] = value
        self.entries.append(entry)
        self.leaves.append(data)

    # -- state, all of it from the entries --------------------------------------------------------------

    def history(self) -> dict[str, list[tuple[int, dict[str, Any]]]]:
        out: dict[str, list[tuple[int, dict[str, Any]]]] = {}
        for index, entry in enumerate(self.entries):
            if entry["type"] != DAY:
                out.setdefault(entry["site"], []).append((index, entry))
        return out

    def days(self) -> list[tuple[int, dict[str, Any]]]:
        return [(i, e) for i, e in enumerate(self.entries) if e["type"] == DAY]

    def readings(self, date: str) -> dict[str, Any]:
        return json.loads(gzip.decompress((self.root / "readings" / f"{date}.json.gz").read_bytes()))

    def tool_set(self, sri: str) -> list[dict[str, Any]]:
        data = (self.root / "sets" / f"{hex_name(sri)}.json").read_bytes()
        if digest_bytes(data) != sri:
            raise RuntimeError(f"stored tool set {sri} does not match its name")
        return json.loads(data)

    # -- one day --------------------------------------------------------------------------------------------

    def take(self, packed: bytes) -> dict[str, Any]:
        """Check a readings file, then append what it changes. All or nothing; a day is taken once."""
        doc = parse_readings(packed)
        date = doc["date"]
        days = self.days()
        if days and date <= days[-1][1]["date"]:
            raise Refused(f"{date} is not after {days[-1][1]['date']}, the last day in the log")
        last = {site: rows[-1] for site, rows in self.history().items()}
        # Sites do not drop their tools together; a reader that stopped seeing them does (Chromium 161 hid every
        # Shopify store's from the first recorder). Such a day is a fault of ours and is not written down.
        offering = {site for site, (_, entry) in last.items() if entry["type"] == TOOLS}
        opened = [r for r in doc["sites"] if r["site"] in offering and r["status"] in ("tools", "no-tools")]
        lost = sum(r["status"] == "no-tools" for r in opened)
        if lost >= LOST_MIN and lost > LOST_SHARE * len(opened):
            raise Refused(f"{lost} of {len(opened)} sites on record show no tools on the same day: the reader is at fault")
        sets: dict[str, bytes] = {}
        fresh: list[dict[str, Any]] = []
        count = {"listed": doc["listed"], "read": len(doc["sites"]), "withTools": 0, "firstSeen": 0, "changed": 0, "gone": 0,
                 "unsteady": 0}
        for row in doc["sites"]:
            at, before = last.get(row["site"], (None, None))
            if row["status"] == "tools":
                count["withTools"] += 1
                if before is not None and before.get("toolSet") == row["toolSet"]:
                    continue
                if row.get("again", {}).get("toolSet") != row["toolSet"]:
                    count["unsteady"] += 1
                    continue
                sets[row["toolSet"]] = to_bytes(row["tools"])
                entry = {"type": TOOLS, "site": row["site"], "url": row["url"], "readAt": row["at"],
                         "readAgainAt": row["again"]["at"], "toolSet": row["toolSet"], "tools": len(row["tools"])}
                count["firstSeen" if before is None else "changed"] += 1
            elif row["status"] == "no-tools" and before is not None and before["type"] == TOOLS and self._gone(row["site"], days, before):
                entry = {"type": NONE, "site": row["site"], "url": row["url"], "readAt": row["at"]}
                count["gone"] += 1
            else:
                continue
            if at is not None:
                entry["previous"] = at
            fresh.append(entry)
        fresh.append({"type": DAY, "date": date, "startedAt": doc["startedAt"], "endedAt": doc["endedAt"], "reader": doc["reader"],
                      "browser": doc["browser"], "readings": digest_bytes(gzip.decompress(packed)), **count})
        for sri, data in sets.items():
            save(self.root / "sets" / f"{hex_name(sri)}.json", data)
        save(self.root / "readings" / f"{date}.json.gz", packed)
        lines = [canonicalize(e) for e in fresh]
        save(self.root / "entries.jsonl", b"".join(line + b"\n" for line in self.leaves + lines), 0o600)
        for entry, line in zip(fresh, lines, strict=True):
            self._add(entry, line)
        return fresh[-1]

    def _gone(self, site: str, days: list, before: dict[str, Any]) -> bool:
        """Today's empty page is the third in a row, all after the entry it would end. A day the site refused or
        did not answer neither counts nor starts the count again."""
        seen = 1
        for _, day in reversed(days):
            if seen >= GONE_AFTER or day["date"] <= before["readAt"][:10]:
                break
            row = next((r for r in self.readings(day["date"])["sites"] if r["site"] == site), None)
            if row is not None and row["status"] == "tools":
                return False
            seen += row is not None and row["status"] == "no-tools"
        return seen >= GONE_AFTER

    # -- head and tiles -------------------------------------------------------------------------------------

    def key(self):
        return issuer_key(self.root / "key" / "ed25519.seed", create=not (self.root / "key" / "head.json").exists())

    def sign(self) -> str:
        key, root = self.key(), self.root_at(self.size)
        write_head_marker(self.root / "key" / "head.json", self.size, root.hex())
        return sign_checkpoint(key, ORIGIN, self.size, root)

    def vkey(self) -> str:
        return vkey(ORIGIN, LOG_KEY_TYPE, self.key().public_key_bytes)

    def tiles(self) -> dict[str, bytes]:
        """Every tile of the tree as it stands, by its path below the prefix."""
        out: dict[str, bytes] = {}
        level = 0
        while (nodes := self.size >> (TILE_HEIGHT * level)) > 0:
            for index in range((nodes + TILE_WIDTH - 1) // TILE_WIDTH):
                first = index * TILE_WIDTH
                width = min(TILE_WIDTH, nodes - first)
                part = None if width == TILE_WIDTH else width
                out[tile_path(level, index, part)] = b"".join(self.node(TILE_HEIGHT * level, first + i) for i in range(width))
                if level == 0:
                    out[tile_path(None, index, part)] = b"".join(
                        len(d).to_bytes(2, "big") + d for d in self.leaves[first:first + width])
            level += 1
        return out


def parse_readings(packed: bytes) -> dict[str, Any]:
    """The reader opens hostile pages, so its file is read as untrusted data: shape, sizes and every digest."""
    try:
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
            data = f.read(MAX_READINGS + 1)
        if len(data) > MAX_READINGS:
            raise Refused("readings file too large")
        doc = json.loads(data)
    except (OSError, EOFError, ValueError) as exc:
        raise Refused(f"unreadable: {exc}") from exc
    if not isinstance(doc, dict) or doc.get("type") != "histor-web-readings/1" or not isinstance(doc.get("sites"), list):
        raise Refused("not a readings file")
    if not _DATE.match(str(doc.get("date"))) or not all(_TIME.match(str(doc.get(k))) for k in ("startedAt", "endedAt")):
        raise Refused("bad dates")
    if not isinstance(doc.get("listed"), int) or any(not isinstance(doc.get(k), str) or len(doc[k]) > 80 for k in ("reader", "browser")):
        raise Refused("bad header")
    if "walk" in doc:
        walk = doc["walk"]
        numbers = [*walk["totals"].values(), walk.get("listSize"), walk.get("top")] if isinstance(walk, dict) and isinstance(
            walk.get("totals"), dict) and len(walk["totals"]) <= 40 else [None]
        if not all(type(v) is int and 0 <= v < 10**9 for v in numbers) or not _TIME.match(str(walk.get("updatedAt"))):
            raise Refused("bad walk")
    names = set()
    for row in doc["sites"]:
        site = row.get("site") if isinstance(row, dict) else None
        if not isinstance(site, str) or not _SITE.match(site) or ".." in site or site in names:
            raise Refused(f"bad or repeated site {site!r}")
        names.add(site)
        if not isinstance(row.get("url"), str) or not row["url"].startswith("https://") or len(row["url"]) > 500:
            raise Refused(f"{site}: bad address")
        if not _TIME.match(str(row.get("at"))) or not isinstance(row.get("status"), str):
            raise Refused(f"{site}: bad reading")
        again = row.get("again", {})
        if not isinstance(again, dict) or (again and not _TIME.match(str(again.get("at")))):
            raise Refused(f"{site}: bad second reading")
        if row["status"] == "tools":
            if not isinstance(row.get("tools"), list) or not row["tools"] or digest_bytes(to_bytes(row["tools"])) != row.get("toolSet"):
                raise Refused(f"{site}: the tools do not match their digest")
    return doc


def save(path: Path, data: bytes, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, path)
