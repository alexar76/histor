"""HISTOR Monthly, the count: how many remote MCP servers changed their tool list in the 30 days that end on the 20th.

    python3 -I count.py 2027-01 EXPORT.gz histor-baseline.jsonl.gz OUTDIR [PREVIOUS_OUTDIR]

EXPORT.gz is export.sql's output. Writes summary.json, first-changes.csv and counted.txt.gz (every server counted; the
next issue needs it, it is not published). The rules are fixed for the whole series
(RULES below); a change of a rule gets a new number, and the earlier issues keep theirs.

- The window is 30 days and ends on the 20th at 16:30 UTC, whatever the length of the month.
- A server is counted when the log had read it before the window, still read it in the last three days, and the day's
  published baseline holds it (so nothing an operator asked to leave out is named). Servers read with
  HISTOR's own account are left out by export.sql.
- Hosts with more than 1,000 endpoints are left out, as on /mcp-statistics.
- The FIRST change in the window is the one a pin made at its start would have tripped on.
- The registry grows and newer servers change more often, so the share of two issues is compared on the servers that
  both of them counted (sameServers).
"""
from __future__ import annotations

import collections as C
import csv
import gzip
import json
import re
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

RULES = 1
DAYS = 30
NUM = re.compile(r"\d[\d,.:/%\-TZ]*")
KINDS = ["a tool was removed or renamed", "tools were added", "an input schema changed", "an output schema changed, no input schema",
         "only descriptions changed", "only a number in a description changed"]


def window(month: str) -> tuple[datetime, datetime]:
    until = datetime.strptime(month + "-20T16:30", "%Y-%m-%dT%H:%M")
    return until - timedelta(days=DAYS), until


def only_numbers(diff) -> bool:
    """The description diff [["=",…],["-",…],["+",…]] reads the same once numbers are masked."""
    if not isinstance(diff, list) or not all(isinstance(x, list) and len(x) == 2 and x[0] in ("=", "-", "+") for x in diff):
        return False
    a, b = ("".join(t for s, t in diff if s in keep) for keep in ("=-", "=+"))
    norm = [re.sub(r"\s+", " ", NUM.sub("#", t)) for t in (a, b)]
    return norm[0] == norm[1] and "#" in norm[0] and re.findall(r"\d+", a) != re.findall(r"\d+", b)


def kind(s: dict) -> str:
    if s.get("removed"):
        return KINDS[0]
    if s.get("added"):
        return KINDS[1]
    mod = s.get("modified") or []
    fields = {f for m in mod for f in (m.get("fields") or {})}
    if "inputSchema" in fields:
        return KINDS[2]
    if "outputSchema" in fields:
        return KINDS[3]
    if mod and all(isinstance(m["fields"], dict) and only_numbers(m["fields"].get("description")) for m in mod):
        return KINDS[5]
    return KINDS[4]


def read_export(path: str) -> tuple[dict, set, dict, dict]:
    targets, big, first, last, section = {}, set(), {}, {}, None
    for line in gzip.open(path, "rt", encoding="utf8", newline="\n"):
        line = line.rstrip("\n")
        if line in ("T", "H", "C", "L", "A"):
            section = line
        elif section == "T":
            i, what, host, endpoint = line.split("|", 3)
            if what == "remote":
                targets[i] = (host, endpoint)
        elif section == "H":
            big.add(line.rsplit("|", 1)[0])
        elif section == "C":
            if line.split("|", 1)[0] in targets:
                i, pinned, at, _package, version, summary = line.split("|", 5)
                first[i] = (pinned, at, version, json.loads(summary[summary.index('{"'):]))
        elif section == "L":
            i, now = line.split("|", 1)
            last[i] = now
    if section != "A":
        raise SystemExit("the export is cut short: it does not end with its closing mark")
    return targets, big, first, last


def count(month: str, export: str, baseline: str) -> tuple[dict, list, list]:
    start, until = window(month)
    base = {json.loads(row)["endpoint"] for n, row in enumerate(gzip.open(baseline, "rt", encoding="utf8")) if n}
    targets, big, first, last = read_export(export)
    kept = {i: t for i, t in targets.items() if t[0] not in big and t[1] in base}
    rows, kinds, same, silent, back, hosts = [], C.Counter(), 0, 0, 0, C.defaultdict(list)
    for i, (host, endpoint) in kept.items():
        hosts[host].append(i in first)
        if i not in first:
            continue
        pinned, at, version, summary = first[i]
        what, (a, _, b), returned = kind(summary), version.partition(">"), last[i] == pinned
        kinds[what] += 1
        same += a == b
        silent += not a and not b
        back += returned
        rows.append((endpoint, at, what, "no" if a == b else "yes", "yes" if returned else "no"))
    n = len(kept)
    when = [datetime.fromisoformat(r[1].rstrip("Z").split(".")[0]) for r in rows]
    if not rows or min(when) < start or max(when) >= until:
        raise SystemExit("a change lies outside the window, or there is none")
    return {"issue": month, "rules": RULES, "from": start.isoformat() + "Z", "until": until.isoformat() + "Z", "servers": n, "hosts": len(hosts),
            "hostsLeftOut": sorted(big), "changed": len(rows), "changedShare": round(100 * len(rows) / n, 1),
            "meanShareWithEachHostOnce": round(100 * statistics.mean(sum(v) / len(v) for v in hosts.values()), 1),
            "serverVersionDidNotMove": same, "ofThemReportNoVersion": silent, "backToThePinnedSet": back,
            "firstChange": {k: kinds[k] for k in KINDS},
            "stillMatchingByDay": [round(100 * (1 - sum(w < start + timedelta(days=d) for w in when) / n), 1) for d in range(DAYS + 1)]}, sorted(rows), sorted(t[1] for t in kept.values())


def same_servers(rows: list, counted: list, previous: Path) -> dict:
    """The change share of the servers that this issue and the previous one both counted, in each of the two windows."""
    with gzip.open(previous / "counted.txt.gz", "rt", encoding="utf8") as fh:
        both = set(counted) & set(fh.read().split("\n"))
    with (previous / "first-changes.csv").open(newline="") as fh:
        then = sum(row["endpoint"] in both for row in csv.DictReader(fh))
    now = sum(r[0] in both for r in rows)
    return {"previousIssue": json.loads((previous / "summary.json").read_text())["issue"], "servers": len(both),
            "changedShare": round(100 * now / len(both), 1), "changedShareThen": round(100 * then / len(both), 1)}


def main(month: str, export: str, baseline: str, out: str, previous: str = "") -> None:
    result, rows, counted = count(month, export, baseline)
    if previous:
        result["sameServers"] = same_servers(rows, counted, Path(previous))
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    (o / "summary.json").write_text(json.dumps(result, indent=1) + "\n")
    (o / "counted.txt.gz").write_bytes(gzip.compress("\n".join(counted).encode(), mtime=0))
    with (o / "first-changes.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["endpoint", "first_change_at", "what_changed", "server_version_moved", "same_as_pinned_at_the_end"])
        w.writerows(rows)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    if len(sys.argv) not in (5, 6):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
