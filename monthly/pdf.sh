#!/usr/bin/env bash
# pdf.sh OUT: print every issue's page to OUT/<issue>/histor-monthly-<issue>.pdf with Chrome (A4, the page's own print styles).
# An issue that already has its PDF is left alone: a published file does not change. To print again, remove it first.
set -euo pipefail
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
out="$(cd "$1" && pwd)"
for page in "$out"/20??-??/index.html; do
  dir="$(dirname "$page")"; pdf="$dir/histor-monthly-$(basename "$dir").pdf"
  [ -s "$pdf" ] && { echo "kept $pdf"; continue; }
  profile="$(mktemp -d)"
  "$CHROME" --headless=new --disable-gpu --no-first-run --user-data-dir="$profile" --no-pdf-header-footer --print-to-pdf="$pdf" "file://$page" 2> /dev/null &
  pid=$!
  for _ in $(seq 40); do [ -s "$pdf" ] && ! kill -0 $pid 2> /dev/null && break; sleep 0.5; done
  kill $pid 2> /dev/null || true
  [ -s "$pdf" ] || { echo "no PDF for $page" >&2; exit 1; }
  echo "printed $pdf"
done
