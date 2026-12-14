#!/bin/sh
# The receiver stores ciphertext. The passphrase stays on the HISTOR host and with the operator.
set -eu
# Receiver URL (host included) is host-only: /etc/histor-backup/secondary-repo, one line,
# ssh://aicom-backup@<receiver>/srv/aicom-backups/histor-db-secondary. Not kept in the mirrored tree.
BORG_REPO=$(cat /etc/histor-backup/secondary-repo)
case "$BORG_REPO" in
  ssh://aicom-backup@*/srv/aicom-backups/histor-db-secondary) ;;
  *) echo 'histor-borg-secondary: /etc/histor-backup/secondary-repo is missing or not the reviewed destination' >&2; exit 2 ;;
esac
export BORG_REPO
export BORG_PASSCOMMAND='cat /etc/histor-backup/passphrase'
export BORG_RSH='ssh -i /etc/histor-backup/secondary-id-ed25519 -o BatchMode=yes -o IdentitiesOnly=yes -o UserKnownHostsFile=/etc/histor-backup/secondary-known-hosts -o StrictHostKeyChecking=yes -o ServerAliveInterval=30'
export BORG_BASE_DIR=/var/lib/histor-backup/borg-secondary
export BORG_RELOCATED_REPO_ACCESS_IS_OK=no
export BORG_UNKNOWN_UNENCRYPTED_REPO_ACCESS_IS_OK=no
exec borg "$@"
