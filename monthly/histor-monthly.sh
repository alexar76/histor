#!/usr/bin/env bash
# Counts one issue of HISTOR Monthly on the log's host; publishes nothing. Installed as /usr/local/sbin/histor-monthly and run
# by histor-monthly.timer on the 20th at 18:00 UTC, an hour and a half after the window closes.
#   histor-monthly [2027-01]     the issue; without it, the current month's
# Result: /var/lib/histor-monthly/<issue>/ (summary.json, first-changes.csv, counted.txt.gz, export.gz) and a Telegram line.
# An issue that is already counted is left alone: its numbers may be published.
set -euo pipefail
LIB="${HISTOR_MONTHLY_LIB:-/usr/local/lib/histor-monthly}"; ROOT="${HISTOR_MONTHLY_DIR:-/var/lib/histor-monthly}"
DB="${HISTOR_DB_CONTAINER:-histor-log-v2-db-1}"; BASELINE="${HISTOR_BASELINE_DIR:-/var/lib/histor-datasets/baseline}"
issue="${1:-$(date -u +%Y-%m)}"
[[ "$issue" =~ ^20[0-9]{2}-(0[1-9]|1[0-2])$ ]] || { echo "usage: histor-monthly [YYYY-MM]" >&2; exit 2; }
until="${issue}-20T16:30:00Z"; from="$(date -u -d "$until - 30 days" +%FT%TZ)"; still="$(date -u -d "$until - 3 days" +%FT%TZ)"
[[ "$(date -u +%s)" -ge "$(date -u -d "$until" +%s)" ]] || { echo "the window of $issue closes at $until" >&2; exit 2; }
out="$ROOT/$issue"; [[ ! -e "$out/summary.json" ]] || { echo "$out is counted already"; exit 0; }
previous="$(ls -1d "$ROOT"/20??-?? 2> /dev/null | sort | awk -v now="$out" '$0 < now' | tail -1 || true)"
mkdir -p "$ROOT"; work="$(mktemp -d "$ROOT/.work.XXXXXX")"; trap 'rm -rf "$work"' EXIT
docker exec -i -e PGOPTIONS="-c default_transaction_read_only=on -c statement_timeout=600000" "$DB" \
  psql -U histor -d histor -At -v ON_ERROR_STOP=1 -v from="$from" -v until="$until" -v still="$still" < "$LIB/export.sql" | gzip -6 > "$work/export.gz"
day="$BASELINE/days/histor-baseline-${until:0:10}.jsonl.gz"; [[ -r "$day" ]] || day="$BASELINE/histor-baseline.jsonl.gz"
python3 -I "$LIB/count.py" "$issue" "$work/export.gz" "$day" "$work" ${previous:+"$previous"}
chmod 0755 "$work"; mv "$work" "$out"; trap - EXIT
said="$(python3 -I -c 'import json,sys; r=json.load(open(sys.argv[1])); print("%s%% из %d серверов сменили список" % (r["changedShare"], r["servers"]))' "$out/summary.json")"
[[ -n "${HISTOR_MONTHLY_QUIET:-}" ]] || /usr/local/sbin/histor-notify "HISTOR Monthly, выпуск $issue посчитан: $said. Дальше: проверить, написать заголовок и наблюдение, напечатать PDF и выложить (histor/monthly/README.md)." || echo "not notified" >&2
