#!/usr/bin/env python3
"""Publish selected nonsecret metadata from the actual target HISTOR container.

Installed as /usr/local/sbin/histor-runtime-publish on the HISTOR host (histor-runtime-publish.timer).
"""
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

DIRECTORY = Path('/run/histor-runtime')
# The container whose image MOMUS's daily quality run is bound to. Log v2 takes over on switch day
# (artifacts/histor-v2-takeover-2026-12-20): a systemd drop-in sets HISTOR_RUNTIME_CONTAINER=histor-log-v2-log-1.
ALLOWED_CONTAINERS = ('histor-histor-1', 'histor-log-v2-log-1')
CONTAINER = os.environ.get('HISTOR_RUNTIME_CONTAINER', 'histor-histor-1')
if CONTAINER not in ALLOWED_CONTAINERS:
    raise SystemExit('HISTOR_RUNTIME_CONTAINER names no HISTOR log container')


def inspect_runtime(*, runner=None, now=None):
    runner = subprocess.run if runner is None else runner
    template = '{"imageDigest":{{json .Image}},"running":{{json .State.Running}},"container":{{json .Name}}}'
    result = runner(['docker', 'inspect', '--format', template, CONTAINER],
                    capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise RuntimeError('HISTOR runtime inspection failed; output withheld')
    raw = json.loads(result.stdout)
    if raw.get('container') != '/' + CONTAINER or type(raw.get('running')) is not bool:
        raise RuntimeError('Unexpected HISTOR runtime container')
    if not isinstance(raw.get('imageDigest'), str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', raw['imageDigest']):
        raise RuntimeError('Invalid HISTOR image digest')
    return {'service': 'histor', 'container': CONTAINER, 'imageDigest': raw['imageDigest'],
            'running': raw['running'], 'capturedAt': time.time() if now is None else now}


def main():
    os.umask(0o022)
    value = inspect_runtime()
    DIRECTORY.mkdir(mode=0o755, parents=True, exist_ok=True)
    metadata = DIRECTORY.stat()
    if metadata.st_uid != 0 or DIRECTORY.is_symlink() or metadata.st_mode & 0o022:
        raise RuntimeError('Runtime directory must be root-owned, not writable by others, and not a symlink')
    fd, name = tempfile.mkstemp(prefix='.live-', dir=DIRECTORY)
    try:
        with os.fdopen(fd, 'w') as target:
            json.dump(value, target, separators=(',', ':'))
            target.write('\n')
            target.flush()
            os.fsync(target.fileno())
            os.fchmod(target.fileno(), 0o644)
        os.replace(name, DIRECTORY / 'live.json')
    finally:
        Path(name).unlink(missing_ok=True)


if __name__ == '__main__':
    main()
