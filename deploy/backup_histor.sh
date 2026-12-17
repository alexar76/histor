#!/usr/bin/env bash
# Nightly backup of HISTOR's log and keys. Installed as /usr/local/sbin/histor-backup and run by
# histor-backup.timer, both set up by scripts/deploy_histor.sh.
#
# What is irreplaceable: the issuer key (lose it and the log's identity is gone — a new key is a
# new log) and the Postgres log itself. Both live in single Docker volumes on one host, so this
# keeps local, dated copies: a pg_dump (custom format, checked with pg_restore --list) and a tar of
# the data volume (the keys and the tree-head marker). 0600 files in a 0700 directory, 1 day (the
# last two nights): each dump is about the size of the log (2.3 GB on 2026-11-03, 9.3 GB on 2026-11-24), and
# the dump taken by hand before a deploy lands here too, so 14 days filled the host's disk and on
# 2026-11-03 five days (10 GB) held it above 85 %. Three nights (26 GB) on 2026-11-24 → two: the
# off-host backup (histor-offhost-backup) takes its own dump and keys every night as well.
# Set HISTOR_BACKUP_KEEP_DAYS for a longer local history.
#
# Local copies survive a dropped volume or a botched restore, not the loss of the host. Copy
# /var/backups/histor somewhere else too (see docs/operations.md, "Backups").
set -euo pipefail

DIR="${HISTOR_BACKUP_DIR:-/var/backups/histor}"
KEEP_DAYS="${HISTOR_BACKUP_KEEP_DAYS:-1}"
PG="${HISTOR_PG_CONTAINER:-histor-histor-postgres-1}"
APP="${HISTOR_APP_CONTAINER:-histor-histor-1}"

umask 077
mkdir -p "$DIR"
chmod 700 "$DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

# Capture the marker before the database snapshot. The append-only database may be newer
# than this marker, but a marker copied after pg_dump could refer to a newer tree than
# the dump contains and would correctly make a restore refuse to start.
# An independent witness is required to detect an older database and marker restored together.
keys="$DIR/keys-$stamp.tar"
docker cp "$APP:/data" - > "$keys.part"  # a tar stream of the data volume: issuer.key, provider keys, sth-marker.json
# Read the whole listing, then look. `tar -tf | grep -q` under pipefail failed whenever issuer.key was listed before
# the last entry: grep -q exits at the first match, tar's next write hits the closed pipe ("tar: stdout: write
# error"), and the pipeline counts as failed. The run of 2026-12-16 stopped here with issuer.key present.
listing="$(tar -tf "$keys.part")" || { echo "the data volume copy is not a readable tar" >&2; rm -f "$keys.part"; exit 1; }
grep -q 'issuer.key$' <<< "$listing" || { echo "no issuer.key in the data volume copy" >&2; rm -f "$keys.part"; exit 1; }
mv "$keys.part" "$keys"

dump="$DIR/histor-$stamp.dump"
docker exec "$PG" pg_dump -U histor -d histor -Fc > "$dump.part"
docker exec -i "$PG" pg_restore --list < "$dump.part" > /dev/null  # a dump that does not list is not a backup
mv "$dump.part" "$dump"

# Keep the newest KEEP_DAYS + 1 of each (the last two nights by default). By count, not age:
# `find -mtime +2` rounds down to whole days, and a run a few minutes earlier than the night
# before kept a fourth 2.8 GB dump (2026-11-07: four, 10.7 GB, with the host at 92 %).
for pattern in 'histor-*.dump' 'keys-*.tar'; do
  find "$DIR" -maxdepth 1 -type f -name "$pattern" -printf '%T@ %p\n' | sort -rn | tail -n +"$((KEEP_DAYS + 2))" \
    | cut -d' ' -f2- | while IFS= read -r old; do rm -f -- "$old"; done
done
echo "histor backup: $(du -h "$dump" | cut -f1) log, keys copied → $DIR"
