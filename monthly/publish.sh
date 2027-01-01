#!/usr/bin/env bash
# publish.sh [--dry]: build HISTOR Monthly on this machine and put it at https://histor.modelmarket.dev/datasets/monthly/.
# Takes the counts from the log's host, makes the pages (page.py) and the missing PDFs (pdf.sh), sends them back.
# PDFs already published are fetched first and never printed again. Nothing on the host is deleted.
set -euo pipefail
HOST="${HISTOR_HOST:-histor-new}"; LIVE=/var/lib/histor-datasets/monthly; here="$(cd "$(dirname "$0")" && pwd)"
PY="$(command -v python3.14 || command -v python3.13 || command -v python3.12 || command -v python3.11)"
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT
mkdir -p "$work/data" "$work/out"
rsync -a --exclude export.gz --exclude counted.txt.gz --exclude '.work*' "$HOST:/var/lib/histor-monthly/" "$work/data/"
ssh "$HOST" "test -d $LIVE" && rsync -a --include '*/' --include '*.pdf' --exclude '*' "$HOST:$LIVE/" "$work/out/"
"$PY" -I -B "$here/page.py" "$work/data" "$work/out"
bash "$here/pdf.sh" "$work/out"
if [ "${1:-}" = --dry ]; then mkdir -p "${OUT:?set OUT to a folder for --dry}"; cp -R "$work/out/." "$OUT/"; echo "built in $OUT, nothing sent"; exit 0; fi
chmod -R u=rwX,go=rX "$work/out"
rsync -rtp --itemize-changes "$work/out/" "$HOST:$LIVE/"
for p in "" feed.xml $(cd "$work/out" && find . -type f ! -name index.html ! -name feed.xml | sed 's|^\./||') $(cd "$work/out" && ls -d 20??-??/); do
  code="$(curl -s -o /dev/null --max-time 20 -w '%{http_code}' "https://histor.modelmarket.dev/datasets/monthly/$p")"; echo "$code /datasets/monthly/$p"; [ "$code" = 200 ]
done
