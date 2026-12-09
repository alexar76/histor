#!/usr/bin/env bash
# Once a day: ask each witness that is paused in the witnesses file whether it takes the log again, and end the
# pause on this host when it does. Installed as /usr/local/sbin/histor-witness-resume, run by
# histor-witness-resume.timer.
#
# A paused witness ("paused": "<why>" in $CONF, see `histor witness-submit`) is left out of the 15-minute pushes, so
# nothing would notice the day its operator resets it: its cosignature reaches the log only in the answer to a push.
# On 2026-12-08 witness.gdbsecurity.com was left holding a checkpoint of a history the log abandoned; it was paused
# the next day and its operator was written to. This asks it once a day (two requests at most: the first comes back
# 409 with the size it holds) with the same command the pushes use, from the service's own image. A real cosignature
# under the witness's listed key ends the pause: the "paused" line leaves $CONF (the previous file is kept beside it),
# the next 15-minute push includes the witness again, and the operator gets one message. A refusal is the expected
# answer and not a failure; nothing changes then.
#
# The repository's copy of the list (histor/deploy/witnesses.staging.json) is not on this host: the message says to
# remove the line there too, or the next install from the repository pauses the witness again.
#
# Exit status: 0 unless the witnesses file cannot be read or rewritten.
set -euo pipefail

APP="${HISTOR_APP_CONTAINER:-histor-histor-1}"
CONF="${HISTOR_WITNESSES_FILE:-/etc/histor/witnesses.json}"
STATE_DIR="${HISTOR_WITNESS_STATE_DIR:-/var/lib/histor-witness}"
UIDGID="${HISTOR_UIDGID:-65532:65532}"
NOTIFY="${HISTOR_NOTIFY:-/usr/local/sbin/histor-notify}"
# For tests: a command that stands in for the push to one witness. It gets the one-entry witnesses file as $1,
# prints what `histor witness-submit` would print and exits like it.
PROBE="${HISTOR_WITNESS_RESUME_PROBE:-}"

if [[ ! -s "$CONF" ]]; then
  echo "no $CONF: nothing to do"
  exit 0
fi

paused="$(python3 - "$CONF" <<'PY'
import json, sys
for entry in json.load(open(sys.argv[1], encoding="utf-8")):
    if isinstance(entry.get("paused"), str) and entry["paused"].strip():
        print(entry.get("name") or entry["vkey"].split("+", 1)[0])
PY
)"
if [[ -z "$paused" ]]; then
  echo "no witness is paused"
  exit 0
fi

work="$(mktemp -d)"
cleanup() { rm -f "$work/probe.json" "$work/env" "$work/out"; rmdir "$work" 2>/dev/null || true; }
trap cleanup EXIT

probe() {  # $1 = the one-entry witnesses file; prints the command's output, returns its status
  if [[ -n "$PROBE" ]]; then
    "$PROBE" "$1"
    return $?
  fi
  local image
  image="$(docker inspect "$APP" --format '{{.Config.Image}}')"
  install -d -m 0700 -o "${UIDGID%%:*}" -g "${UIDGID##*:}" "$STATE_DIR"
  : > "$work/env"
  chmod 600 "$work/env"
  docker inspect "$APP" --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -E '^HISTOR_OPERATOR_TOKEN=' > "$work/env" \
    || { echo "the service has no HISTOR_OPERATOR_TOKEN" >&2; return 2; }
  docker run --rm --name histor-witness-resume --user "$UIDGID" --read-only --tmpfs /tmp \
    --cap-drop ALL --security-opt no-new-privileges:true --memory 256m --pids-limit 32 \
    --network host --env-file "$work/env" -v "$1:/witnesses.json:ro" -v "$STATE_DIR:/state" \
    --entrypoint python "$image" \
    -m histor witness-submit --log http://127.0.0.1:9490 \
    --witnesses-file /witnesses.json --state /state/witness-resume-state.json --submit-to-log
}

while IFS= read -r name; do
  [[ -n "$name" ]] || continue
  python3 - "$CONF" "$name" "$work/probe.json" <<'PY'
import json, sys
conf, name, out = sys.argv[1:4]
for entry in json.load(open(conf, encoding="utf-8")):
    if (entry.get("name") or entry["vkey"].split("+", 1)[0]) == name:
        one = {k: v for k, v in entry.items() if k not in ("paused", "min_interval_s")}
        json.dump([one], open(out, "w", encoding="utf-8"))
        break
else:
    raise SystemExit(f"{name}: not in {conf}")
PY
  chmod 644 "$work/probe.json"
  status=0
  probe "$work/probe.json" > "$work/out" 2>&1 || status=$?
  # A kept cosignature is printed as a signed-note line: an em dash, the key name, the signature.
  if [[ $status -eq 0 ]] && grep -qF -- "— $name " "$work/out"; then
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    cp -p "$CONF" "$CONF.before-resume-$stamp"
    python3 - "$CONF" "$name" <<'PY'
import json, os, sys
conf, name = sys.argv[1:3]
raw = open(conf, encoding="utf-8").read()
entries = json.loads(raw)
for entry in entries:
    if (entry.get("name") or entry["vkey"].split("+", 1)[0]) == name:
        entry.pop("paused", None)
tmp = conf + ".tmp"
with open(tmp, "w", encoding="utf-8") as fh:
    json.dump(entries, fh, indent=2 if raw.startswith("[\n  {") else 1, ensure_ascii=False)
    fh.write("\n")
st = os.stat(conf)
os.chmod(tmp, st.st_mode & 0o7777)
try:
    os.chown(tmp, st.st_uid, st.st_gid)
except PermissionError:
    pass
os.replace(tmp, conf)
PY
    text="HISTOR: witness $name takes the log again; its pause is removed on the host and the 15-minute pushes include it from now on. Remove the \"paused\" line in histor/deploy/witnesses.staging.json too."
    echo "$name: cosigned; pause removed (previous file: $CONF.before-resume-$stamp)"
    if [[ -x "$NOTIFY" ]]; then
      "$NOTIFY" "$text" || echo "the message was not sent" >&2
    fi
  else
    reason="$({ grep -F "$name" "$work/out" || true; } | { grep -v '^—' || true; } | tail -n 1 | cut -c1-200)"
    echo "$name: still paused (${reason:-no cosignature; exit $status})"
  fi
done <<< "$paused"
exit 0
