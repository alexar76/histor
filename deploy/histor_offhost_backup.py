#!/usr/bin/env python3
"""Encrypted, HISTOR-only off-host backup; no whole-host or VPN roots."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

CONFIG = Path('/etc/histor-backup/config.json')
REVIEWED_REPO_FILE = Path('/etc/histor-backup/reviewed-repo')
STATE = Path('/var/lib/histor-backup')
BORG = '/usr/local/sbin/histor-borg'
SECONDARY_BORG = '/usr/local/sbin/histor-borg-secondary'
# Archives kept on the main receiver. Owner, 2026-12-17: 14 daily, 8 weekly and 6 monthly did not fit the
# receiver: 37 days of archives were 73.5 GiB of an 80 GiB quota and growing by 1 to 2.4 GiB a night.
RETENTION = ('--keep-daily', '7', '--keep-weekly', '4', '--keep-monthly', '2')
# The dated weekly open-data snapshots under /var/lib/histor-datasets stay out of the backup (owner, 2026-12-17).
# They are public at /datasets/<date>/ and each is kept on Hugging Face byte for byte under its tag
# snapshot-<date>; four of them were 33.7 GiB of a 53.7 GB archive and a new one added 8 to 11 GiB every week.
# Everything else in that folder (peers/, feeds/, samples/, the latest link) is still backed up.
WEEKLY_SNAPSHOTS = 'sh:var/lib/histor-datasets/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace('+00:00', 'Z')


def run(args: list[str], *, timeout: int = 120, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if check and proc.returncode:
        # Do not include argv or stdout: they may carry private runtime settings.
        raise RuntimeError(f'{Path(args[0]).name} failed (rc {proc.returncode}): {proc.stderr[-800:]}')
    return proc


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def backup_roots(prefix: Path = Path('/')) -> list[Path]:
    """Explicit service roots. In particular, never glob /etc/histor*."""
    relative = [
        'opt/histor', 'opt/histor-hf',
        'etc/histor', 'etc/histor-hf', 'etc/histor-notify.env',
        'etc/histor-backup/config.json',
        'etc/nginx/sites-available/histor.modelmarket.dev',
        'etc/nginx/sites-enabled/histor.modelmarket.dev',
        'etc/nginx/snippets/indexnow-key.conf',
        'etc/nginx/snippets/histor-runtime-location.conf',
        'etc/letsencrypt/live/histor.modelmarket.dev',
        'etc/letsencrypt/archive/histor.modelmarket.dev',
        'etc/letsencrypt/renewal/histor.modelmarket.dev.conf',
        # Log v2: compose, operator env, WAL tunnel and witness-push files, nginx and its certificate. Its keys and
        # database go in through the snapshot below, like the original log's.
        'opt/histor-log-v2',
        'etc/nginx/sites-available/logs.modelmarket.dev',
        'etc/nginx/sites-enabled/logs.modelmarket.dev',
        'etc/letsencrypt/live/logs.modelmarket.dev',
        'etc/letsencrypt/archive/logs.modelmarket.dev',
        'etc/letsencrypt/renewal/logs.modelmarket.dev.conf',
        'etc/letsencrypt/options-ssl-nginx.conf',
        'etc/letsencrypt/ssl-dhparams.pem',
        'etc/letsencrypt/renewal-hooks/deploy/reload-nginx.sh',
        'var/lib/histor-datasets', 'var/lib/histor-witness',
        # HISTOR for the web (webmcp/): its key, entries, tool sets and daily readings. The entries file is replaced as a
        # whole before the head marker is written, so a copy taken in between is still a log its key has signed.
        'var/lib/histor-web/book', 'opt/histor-web', 'etc/histor-web.env',
        'etc/nginx/snippets/histor-web.conf', 'etc/nginx/snippets/histor-web-headers.conf',
        'usr/local/sbin/histor-offhost-backup', 'usr/local/sbin/histor-borg',
    ]
    selected = {prefix / path for path in relative if (prefix / path).exists() or (prefix / path).is_symlink()}
    for pattern in [
        'usr/local/sbin/histor-*', 'usr/local/lib/histor-*',
        'etc/systemd/system/histor-*.service', 'etc/systemd/system/histor-*.timer',
        'etc/systemd/system/histor-*.service.d', 'etc/systemd/system/histor-*.timer.d',
    ]:
        selected.update(prefix.glob(pattern))
    # Include only the production ACME account named by this lineage, not all accounts.
    renewal = prefix / 'etc/letsencrypt/renewal/histor.modelmarket.dev.conf'
    if renewal.exists():
        text = renewal.read_text()
        account = re.search(r'^account\s*=\s*([A-Za-z0-9_-]+)\s*$', text, re.M)
        server = re.search(r'^server\s*=\s*(\S+)\s*$', text, re.M)
        if account and server and server.group(1).rstrip('/') == 'https://acme-v02.api.letsencrypt.org/directory':
            account_dir = prefix / 'etc/letsencrypt/accounts/acme-v02.api.letsencrypt.org/directory' / account.group(1)
            if account_dir.is_dir():
                selected.add(account_dir)
    return sorted(selected, key=str)


def snapshot_in_order(operations, stage: Path) -> dict:
    """An older marker is valid with a newer DB; the inverse is not valid."""
    keys = operations.copy_keys(stage)
    database = operations.dump_database(stage)
    return {'keys': keys, 'database': database, 'order': ['keys', 'database']}


class SnapshotOperations:
    """One log's keys and database. The original log keeps its key volume; log v2 (logs.modelmarket.dev/log/v2)
    keeps its keys in a bind mount, and its files get the prefix histor-log-v2."""

    def __init__(self, app: str, postgres: str, *, volume: str | None = 'histor_histor-data',
                 bind: str | None = None, prefix: str = 'histor'):
        self.app = app
        self.postgres = postgres
        self.volume = volume
        self.bind = bind
        self.prefix = prefix

    def copy_keys(self, stage: Path) -> dict:
        mounts = json.loads(run(['docker', 'inspect', '--format', '{{json .Mounts}}', self.app]).stdout)
        if self.bind:
            expected = Path(self.bind)
            mount = next((m for m in mounts if m.get('Destination') == '/data' and m.get('Type') == 'bind'), None)
        else:
            expected = Path(f'/var/lib/docker/volumes/{self.volume}/_data')
            mount = next((m for m in mounts if m.get('Destination') == '/data' and m.get('Name') == self.volume), None)
        if not mount or Path(mount['Source']) != expected:
            raise RuntimeError('HISTOR key volume does not match the enrolled volume')
        for required in ['issuer.key', 'sth-marker.json']:
            if not (expected / required).is_file():
                raise RuntimeError('HISTOR key/marker pair is incomplete')
        dest = stage / f'{self.prefix}-data.tar'
        # The volume is represented ONLY by this first snapshot, never by the live root.
        run(['tar', '-C', str(expected), '-cf', str(dest), '.'])
        dest.chmod(0o600)
        with tarfile.open(dest) as archive:
            names = {member.name.removeprefix('./') for member in archive}
            if not {'issuer.key', 'sth-marker.json'} <= names:
                raise RuntimeError('Key archive is missing its issuer or marker')
        return {'file': dest.name, 'sha256': sha256(dest), 'bytes': dest.stat().st_size}

    def dump_database(self, stage: Path) -> dict:
        dest = stage / f'{self.prefix}.sql.gz'
        errors = stage / f'{self.prefix}-pg-dump.stderr'
        with dest.open('wb') as output, errors.open('wb') as err:
            dump = subprocess.Popen(
                ['docker', 'exec', self.postgres, 'pg_dump', '-U', 'histor', '-d', 'histor', '--clean', '--if-exists'],
                stdout=subprocess.PIPE, stderr=err,
            )
            compressor = subprocess.Popen(['gzip', '-1n', '--rsyncable'], stdin=dump.stdout, stdout=output, stderr=err)
            dump.stdout.close()
            try:
                gzip_rc = compressor.wait(timeout=10800)
                dump_rc = dump.wait(timeout=30)
            except BaseException:
                for child in [compressor, dump]:
                    if child.poll() is None:
                        child.kill()
                for child in [compressor, dump]:
                    child.wait(timeout=15)
                raise
        if dump_rc or gzip_rc:
            raise RuntimeError(f'Logical PostgreSQL snapshot failed (pg_dump={dump_rc}, gzip={gzip_rc})')
        run(['gzip', '-t', str(dest)], timeout=1800)
        errors.unlink()
        dest.chmod(0o600)
        return {'file': dest.name, 'sha256': sha256(dest), 'bytes': dest.stat().st_size}


def persist_state(report: dict) -> None:
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    # This directory and its reports contain backup metadata. Only the owner may traverse it.
    # nosemgrep: python.lang.security.audit.insecure-file-permissions.insecure-file-permissions
    os.chmod(STATE, 0o700)
    temp = STATE / 'last-run.json.tmp'
    temp.write_text(json.dumps(report, indent=2) + '\n')
    temp.chmod(0o600)
    os.replace(temp, STATE / 'last-run.json')


def backup_secondary(stage: Path, archive: str) -> dict:
    report = {
        'ok': False, 'archive': archive, 'stage_archive_path': str(stage).lstrip('/'),
        'started_at': utc_now(), 'warnings': [],
    }
    try:
        created = run([SECONDARY_BORG, 'create', '--json', '--lock-wait', '600',
                       '--compression', 'zstd,3', '::' + archive, str(stage)], timeout=14400, check=False)
        if created.returncode:
            raise RuntimeError(f'Secondary Borg archive failed (rc {created.returncode}): {created.stderr[-800:]}')
        result = json.loads(created.stdout)
        stats = result['archive']['stats']
        report['deduplicated_mb'] = round(stats['deduplicated_size'] / 1e6, 1)
        report['ok'] = True
        pruned = run([SECONDARY_BORG, 'prune', '--lock-wait', '600', '--glob-archives', 'files-*',
                      '--keep-last', '2'], timeout=1200, check=False)
        if pruned.returncode:
            report['warnings'].append('Secondary retention failed: ' + pruned.stderr[-500:])
    except Exception as exc:
        if report['ok']:
            report['warnings'].append(f'Secondary retention failed: {exc}')
        else:
            report['error'] = str(exc)
    report['finished_at'] = utc_now()
    return report


def main() -> int:
    os.umask(0o077)
    config = json.loads(CONFIG.read_text())
    # The reviewed receiver URL (host included) lives only on the HISTOR host, never in this mirrored file.
    try:
        reviewed_repo = REVIEWED_REPO_FILE.read_text().strip()
    except OSError as exc:
        raise RuntimeError(f'Reviewed backup destination file is unreadable: {exc.strerror}') from exc
    if (config.get('label') != 'histor-vps' or not reviewed_repo
            or not reviewed_repo.endswith('/srv/aicom-backups/histor-vps')
            or config.get('repo') != reviewed_repo):
        raise RuntimeError('Backup destination differs from the reviewed HISTOR repository')
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_fd = os.open('/run/histor-offhost-backup.lock', os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(lock_fd)
        return 0
    report = {'label': 'histor-vps', 'started_at': utc_now(), 'ok': False, 'pg_dumps': 0, 'errors': [], 'warnings': []}
    stage: Path | None = None
    try:
        if shutil.disk_usage('/var/tmp').free < 5 * 10**9:
            raise RuntimeError('Less than 5 GB free for the logical database snapshot')
        stage = Path(tempfile.mkdtemp(prefix='histor-offhost-backup-', dir='/var/tmp'))
        stage.chmod(0o700)
        snapshot = snapshot_in_order(SnapshotOperations('histor-histor-1', 'histor-histor-postgres-1'), stage)
        log_v2 = snapshot_in_order(SnapshotOperations('histor-log-v2-log-1', 'histor-log-v2-db-1', volume=None,
                                                      bind='/srv/histor-log-v2/data', prefix='histor-log-v2'), stage)
        manifest = {'created_at': utc_now(), 'snapshot': snapshot, 'log_v2': log_v2,
                    'postgresql': {'database': 'histor', 'role': 'histor', 'format': 'plain-gzip-rsyncable'}}
        (stage / 'snapshot.json').write_text(json.dumps(manifest, indent=2) + '\n')
        (stage / 'snapshot.json').chmod(0o600)
        roots = backup_roots()
        archive = 'files-' + datetime.now(UTC).strftime('%Y-%m-%dT%H%M%SZ')
        args = [BORG, 'create', '--json', '--lock-wait', '600', '--compression', 'zstd,6', '--exclude-caches']
        for pattern in ['sh:**/.venv', 'sh:**/venv', 'sh:**/node_modules', 'sh:**/__pycache__', 'sh:**/*.pyc', 'sh:**/.git', 'sh:**/.cache', WEEKLY_SNAPSHOTS]:
            args += ['--exclude', pattern]
        args += ['::' + archive, *map(str, roots), str(stage)]
        with ThreadPoolExecutor(max_workers=1) as secondary_executor:
            secondary = None
            if os.environ.get('HISTOR_SECONDARY_BACKUP') == '1':
                secondary = secondary_executor.submit(backup_secondary, stage, archive)
            try:
                created = run(args, timeout=14400, check=False)
                if created.returncode > 1:
                    raise RuntimeError(f'Borg archive failed (rc {created.returncode}): {created.stderr[-1000:]}')
                result = json.loads(created.stdout)
                stats = result.get('archive', {}).get('stats', {})
                report.update(ok=True, archive=archive, pg_dumps=2, original_mb=round(stats.get('original_size', 0) / 1e6, 1),
                              deduplicated_mb=round(stats.get('deduplicated_size', 0) / 1e6, 1), snapshot=snapshot, log_v2=log_v2,
                              roots=[str(p) for p in roots], stage_archive_path=str(stage).lstrip('/'))
                if created.returncode == 1:
                    report['warnings'].append('Borg completed with file-change warnings: ' + created.stderr[-1000:])
                pruned = run([BORG, 'prune', '--lock-wait', '600', '--glob-archives', 'files-*', *RETENTION], timeout=1200, check=False)
                if pruned.returncode:
                    report['warnings'].append('Retention prune failed: ' + pruned.stderr[-500:])
            finally:
                if secondary is not None:
                    report['secondary'] = secondary.result()
    except Exception as exc:
        report['ok'] = False
        report['errors'].append(str(exc))
    finally:
        if 'secondary' in report:
            report['primary_ok'] = report['ok']
            if not report['secondary']['ok']:
                report['ok'] = False
                report['errors'].append(
                    'Secondary HISTOR backup did not complete; see the secondary result in last-run.json'
                )
        report['finished_at'] = utc_now()
        persist_state(report)
        if stage is not None:
            shutil.rmtree(stage)
        os.close(lock_fd)
    print(json.dumps({k: report.get(k) for k in ['label', 'ok', 'archive', 'original_mb', 'deduplicated_mb',
                                                'errors', 'warnings', 'secondary']}))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
