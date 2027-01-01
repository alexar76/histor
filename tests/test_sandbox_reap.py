"""histor-sandbox-reap deletes the folder of an interrupted run, and nothing that may still be in use."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

REAP = Path(__file__).resolve().parents[1] / "sandbox" / "sandbox_reap.sh"
OLD, FRESH, BUSY = "05fd90abcf4e", "7e0d5bd82317", "2785d652c0b4"
DAY = 86400


@pytest.fixture
def host(tmp_path):
    """A runs folder and a Docker that knows one container, of the run BUSY."""
    runs, tools = tmp_path / "runs", tmp_path / "bin"
    tools.mkdir()
    for name, age in ((OLD, 2 * DAY), (FRESH, 60), (BUSY, 2 * DAY), ("campaigns", 9 * DAY)):
        (runs / name / "pkg").mkdir(parents=True)
        (runs / name / "pkg" / "index.js").write_text("x")
        os.utime(runs / name, (time.time() - age,) * 2)
    (runs / ("a" * 12)).symlink_to(tmp_path / "elsewhere")
    (tmp_path / "elsewhere").mkdir()

    def reap(*args, docker=f'case "$*" in "ps -a --format"*) echo histor-{BUSY}-i;; esac'):
        for name, body in (("docker", docker), ("timeout", 'shift; exec "$@"')):
            (tools / name).write_text(f"#!/bin/sh\n{body}\n")
            (tools / name).chmod(0o755)
        env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "HISTOR_RUNS": str(runs)}
        done = subprocess.run(["bash", str(REAP), *args], env=env, capture_output=True, text=True, timeout=30)
        return done, {p.name for p in runs.iterdir()}

    return reap


def test_only_the_old_run_without_a_container_goes(host):
    done, left = host()
    assert done.returncode == 0, done.stderr
    assert left == {FRESH, BUSY, "campaigns", "a" * 12}
    assert OLD in done.stdout


def test_dry_run_names_the_folder_and_keeps_it(host):
    done, left = host("--dry-run")
    assert OLD in done.stdout and OLD in left


def test_every_folder_stays_when_docker_does_not_answer(host):
    done, left = host(docker="exit 1")
    assert OLD in left
    assert "run folders kept" in done.stdout
