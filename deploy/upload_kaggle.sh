#!/usr/bin/env bash
# Publish a HISTOR snapshot (deploy/export_dataset.sh) as a new version of the Kaggle dataset.
# Installed as /usr/local/sbin/histor-upload-kaggle; histor-export-dataset starts it for the first
# snapshot of each calendar month, and it can be run by hand:
#
#   histor-upload-kaggle                                   the latest snapshot
#   histor-upload-kaggle /var/lib/histor-datasets/2026-12-07
#   histor-upload-kaggle --dry-run [snapshot]              list what would be sent, send nothing
#
# Setup (once, on the host), both files root-only: the dataset id in /etc/histor-kaggle/dataset
# (e.g. alexar76/histor-mcp-tool-definitions; the dataset must exist) and an access token in
# /etc/histor-kaggle/access_token. The token stays in that file: the client is given the file's
# path (KAGGLE_API_TOKEN may be a path), never the value. The client lives in its own venv at
# /opt/histor-kaggle/venv (kaggle pinned below).
#
# Kaggle unpacks the .gz files on its side. The snapshot's README carries a Hugging Face header
# (YAML between --- lines); the dataset description is the README without it.
set -euo pipefail

CONF="${HISTOR_KAGGLE_CONF:-/etc/histor-kaggle}"
VENV="${HISTOR_KAGGLE_VENV:-/opt/histor-kaggle/venv}"
KAGGLE_VERSION="2.2.4"
SIX_VERSION="1.17.0"   # kaggle 2.2.4 imports six and does not declare it
DRY=0
if [[ "${1:-}" == --dry-run ]]; then DRY=1; shift; fi
SNAP="${1:-/var/lib/histor-datasets/latest}"

[[ -f "$SNAP/manifest.json" ]] || { echo "no snapshot at $SNAP" >&2; exit 1; }
SNAP="$(readlink -f "$SNAP")"
if [[ $DRY -eq 0 ]]; then
  [[ -r "$CONF/dataset" && -r "$CONF/access_token" ]] || { echo "not set up: $CONF/dataset and $CONF/access_token" >&2; exit 1; }
  if [[ ! -x "$VENV/bin/kaggle" ]] || ! "$VENV/bin/python" -c "import kaggle" 2> /dev/null; then
    if python3 -c 'import ensurepip' 2> /dev/null; then
      python3 -m venv "$VENV"
      "$VENV/bin/pip" install -q "kaggle==$KAGGLE_VERSION" "six==$SIX_VERSION"
    else
      # The host's python3 has no ensurepip (python3-venv is not installed): make an empty venv and
      # fill it with the pip of another one (the Hugging Face uploader's, unless told otherwise).
      python3 -m venv --without-pip "$VENV"
      "${HISTOR_KAGGLE_PIP:-/opt/histor-hf/venv/bin/pip}" --python "$VENV/bin/python" install -q "kaggle==$KAGGLE_VERSION" "six==$SIX_VERSION"
    fi
  fi
fi

stage="$(mktemp -d "${TMPDIR:-/tmp}/histor-kaggle.XXXXXX")"
trap 'rm -rf "$stage"' EXIT
dataset="$(cat "$CONF/dataset" 2> /dev/null || echo "owner/dataset")"
day="$(python3 -I - "$SNAP" "$stage" "$dataset" <<'PY'
import json
import os
import re
import sys
from pathlib import Path

snap, stage, dataset = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].strip()
manifest = json.loads((snap / "manifest.json").read_text())
day = manifest["createdAt"][:10]
# Everything the snapshot holds, by link: nothing is copied and the snapshot is not written to.
for path in sorted(snap.iterdir()):
    if path.is_file() and (path.name.endswith((".jsonl.gz", ".json", ".bib")) or path.name == "README.md"):
        os.symlink(path, stage / path.name)
readme = (snap / "README.md").read_text(encoding="utf-8")
description = re.sub(r"\A---\n.*?\n---\n", "", readme, count=1, flags=re.S).lstrip()
(stage / "dataset-metadata.json").write_text(json.dumps({
    "title": "HISTOR: MCP tool definitions and how they change",
    "id": dataset,
    "subtitle": "Every remote MCP server's tool list, daily, and every change field by field",
    "description": description,
    "licenses": [{"name": "CC-BY-4.0"}],
}, indent=2), encoding="utf-8")
print(day)
PY
)"

echo "snapshot $day → $dataset:"
for f in "$stage"/*; do
  [[ "$(basename "$f")" == dataset-metadata.json ]] && continue
  printf '  %10s  %s\n' "$(du -Lh "$f" | cut -f1)" "$(basename "$f")"
done
if [[ $DRY -eq 1 ]]; then
  echo "dry run: nothing sent"
  exit 0
fi
KAGGLE_API_TOKEN="$CONF/access_token" "$VENV/bin/kaggle" datasets version -p "$stage" -m "snapshot $day" -r skip
echo "https://www.kaggle.com/datasets/$dataset ← snapshot $day"
