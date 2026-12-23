#!/usr/bin/env bash
# Install the signed daily baseline on the HISTOR host (run there as root, from a checkout of the monorepo).
#   histor/deploy/install_baseline.sh
# Writes /usr/local/sbin/histor-baseline, the unit and the timer, and the page and client beside the file.
# Removal: disable histor-baseline.timer and delete those paths and /var/lib/histor-datasets/baseline.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out=/var/lib/histor-datasets/baseline
install -m 0755 "$here/baseline.sh" /usr/local/sbin/histor-baseline
install -d -m 0755 "$out" "$out/days"
install -m 0644 "$here/baseline-page/index.html" "$here/../clients/python/histor_baseline.py" \
  "$here/../../mcp-tool-set-digest/implementations/python/tool_set_digest.py" "$out/"
install -m 0644 "$here/histor-baseline.service" "$here/histor-baseline.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now histor-baseline.timer
echo "installed; first run: systemctl start histor-baseline.service"
