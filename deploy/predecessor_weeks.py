#!/usr/bin/env python3
"""Make the ``histor.predecessor-weeks/v1`` document from a frozen predecessor log, for its successor's
``histor lineage import-predecessor-weeks``. Run it on the host where both PostgreSQL containers run; it only reads.

    python3 predecessor_weeks.py --api http://127.0.0.1:9490 --db OLD_DB_CONTAINER --successor-db NEW_DB_CONTAINER \\
        --origin histor.modelmarket.dev/log --successor logs.modelmarket.dev/log/v2 > weeks.json

Whole weeks come from the predecessor's own API (it counted each once and kept it). For the week in which it stopped
the document also carries the counts per server, so a server that changed in both logs is counted once.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from datetime import UTC, date, datetime, timedelta

FIRST_MONDAY = date(2026, 9, 21)   # 2026-W39: the log's first observations are of 2026-09-23
MOVED = " OR ".join(f"(from_{v} IS NOT NULL AND to_{v} IS NOT NULL AND from_{v} <> to_{v})"
                    for v in ("package_version", "server_version", "registry_version"))


def rows(container: str, sql: str) -> list[list[str]]:
    out = subprocess.run(["docker", "exec", "-i", container, "sh", "-c",  # noqa: S603, S607
                          'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -At -F "|"'],
                         input=f"SET default_transaction_read_only=on;\n{sql};\n", text=True, capture_output=True, check=True)
    return [line.split("|") for line in out.stdout.splitlines() if line and line != "SET"]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("api", "db", "successor-db", "origin", "successor"):
        p.add_argument(f"--{name}", required=True)
    a = p.parse_args()
    last = rows(a.db, "SELECT MAX(observed_at) FROM changes")[0][0]
    stopped = datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    weeks, monday = [], FIRST_MONDAY
    while monday <= stopped.date():
        y, w, _ = monday.isocalendar()
        with urllib.request.urlopen(f"{a.api}/api/v1/weekly/{y}-W{w:02d}", timeout=60) as r:  # noqa: S310 - operator's URL
            week = json.load(r)
        weeks.append({k: v for k, v in week.items() if k not in ("type", "week", "complete")})
        monday += timedelta(days=7)
    start, end = weeks[-1]["from"], weeks[-1]["until"]
    span = f"observed_at >= '{start}' AND observed_at < '{end}'"
    month = (stopped - timedelta(days=30)).strftime("%Y-%m-%dT%H:00:00Z")
    late = [r[0] for r in rows(a.successor_db, f"SELECT id FROM targets WHERE first_listed >= '{last}'")]
    known = {r[0] for r in rows(a.db, "SELECT id FROM targets")}
    json.dump({
        "type": "histor.predecessor-weeks/v1", "origin": a.origin, "successor": a.successor, "lastRecordAt": last,
        "createdAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "weeks": weeks,
        "last": {
            "changed": {t: [int(n), int(u)] for t, n, u in rows(
                a.db, f"SELECT target_id, COUNT(*), SUM(CASE WHEN {MOVED} THEN 0 ELSE 1 END) FROM changes "  # noqa: S608
                      f"WHERE {span} GROUP BY target_id ORDER BY target_id")},
            "extras": {t: int(n) for t, n in rows(
                a.db, f"SELECT target_id, COUNT(*) FROM extras_changes WHERE {span} GROUP BY target_id ORDER BY target_id")},  # noqa: S608
        },
        "changesByHour": {h: int(n) for h, n in rows(
            a.db, f"SELECT SUBSTR(observed_at, 1, 13), COUNT(*) FROM changes WHERE observed_at >= '{month}' GROUP BY 1 ORDER BY 1")},  # noqa: S608
        "listedBefore": sorted(t for t in late if t in known),
    }, sys.stdout, ensure_ascii=False, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
