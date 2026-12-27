#!/usr/bin/env bash
# The signed daily baseline (histor/baseline.py), published at https://histor.modelmarket.dev/datasets/baseline/.
# Installed as /usr/local/sbin/histor-baseline and run once a day by histor-baseline.timer.
#
# Like the weekly export (deploy/export_dataset.sh) it runs in a throw-away container from the service's own image:
# same database, the data volume READ-ONLY (the log's key signs the header), no network but the compose one, and only
# the settings it reads, never the API keys or sandbox tokens. The other observers' digests come from the daily
# cross-check's published files ($PEERS, read-only; histor-peers.timer, 12:00 UTC). It takes about a minute and does not wait for a crawl:
# it reads one database snapshot.
#
# Output: $DIR/histor-baseline.jsonl.gz (replaced in one step) and $DIR/days/histor-baseline-<date>.jsonl.gz, the
# newest $KEEP days, so that a client can show which file it compared with. The client published beside the file must be
# able to read it first: a file it refuses is not published.
set -euo pipefail

DIR="${HISTOR_BASELINE_DIR:-/var/lib/histor-datasets/baseline}"
KEEP="${HISTOR_BASELINE_KEEP:-30}"
APP="${HISTOR_APP_CONTAINER:-histor-log-v2-log-1}"
VOLUME="${HISTOR_DATA_VOLUME:-/srv/histor-log-v2/data}"
PEERS="${HISTOR_PEERS_DIR:-/var/lib/histor-datasets/peers}"
NETWORK="${HISTOR_NETWORK:-histor-log-v2_default}"
# Fewer rows than this is a broken read, not a day's news (71,421 on 2026-12-23).
MIN_ROWS="${HISTOR_BASELINE_MIN_ROWS:-50000}"
UIDGID="65532:65532"
NAME="histor-baseline.jsonl.gz"
day="$(date -u +%F)"

install -d -m 0755 "$DIR" "$DIR/days"
staging="$(mktemp -d /var/lib/histor-datasets/.staging/baseline.XXXXXX)"
envfile="$(mktemp)"
trap 'rm -rf "$staging" "$envfile"' EXIT
chown "$UIDGID" "$staging"
chmod 600 "$envfile"
image="$(docker inspect "$APP" --format '{{.Config.Image}}')"
docker inspect "$APP" --format '{{range .Config.Env}}{{println .}}{{end}}' \
  | grep -E '^(HISTOR_PROFILE|HISTOR_DATABASE_URL|HISTOR_OPERATOR_TOKEN|HISTOR_PUBLIC_BASE|HISTOR_DATA_DIR|HISTOR_OPT_OUT|HISTOR_PQC)=' \
  > "$envfile"

run=(docker run --rm --user "$UIDGID" --read-only --tmpfs /tmp --cap-drop ALL
     --security-opt no-new-privileges:true --memory 1g --pids-limit 64)
timeout 600 "${run[@]}" --name "histor-baseline-$day" --network "$NETWORK" --env-file "$envfile" \
  -v "$VOLUME:/data:ro" -v "$staging:/out" -v "$PEERS:/peers:ro" -e HISTOR_PEERS_DIR=/peers --entrypoint python "$image" -m histor.baseline "/out/$NAME"

# Read it back the way a stranger does: the published client, no network, no key but the public one.
timeout 120 "${run[@]}" --network none -v "$staging:/out:ro" -v "$DIR:/client:ro" -e PYTHONDONTWRITEBYTECODE=1 \
  --entrypoint python "$image" -c "
import sys
sys.path.insert(0, '/client')
from histor_baseline import Baseline
rows = len(Baseline.read('/out/$NAME').rows)
assert rows >= $MIN_ROWS, f'only {rows} rows'
print(f'baseline: {rows} rows, verified')"

install -m 0644 "$staging/$NAME" "$DIR/days/histor-baseline-$day.jsonl.gz"
install -m 0644 "$staging/$NAME" "$DIR/$NAME.new" && mv -f "$DIR/$NAME.new" "$DIR/$NAME"
# Only this job's own dated files are pruned.
find "$DIR/days" -maxdepth 1 -name 'histor-baseline-20??-??-??.jsonl.gz' | sort | head -n -"$KEEP" | xargs -r rm -f
