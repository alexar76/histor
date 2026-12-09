"""deploy/witness_resume.sh: the daily question to a paused witness, and the end of the pause when it cosigns.

The script runs on the host; here the push to the witness is replaced by a stand-in command
(HISTOR_WITNESS_RESUME_PROBE), so no witness and no Docker are involved."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "deploy" / "witness_resume.sh"
PAUSED = "holds a checkpoint of the history abandoned on 2026-12-08"

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")


def entries(paused: bool = True) -> list[dict]:
    stuck = {"name": "stuck.test/w", "vkey": "stuck.test/w+abcd1234+BAAA", "url": "http://stuck.test", "min_interval_s": 1500}
    if paused:
        stuck["paused"] = PAUSED
    return [{"name": "w.test/w", "vkey": "w.test/w+0a0b0c0d+BAAA", "url": "http://w.test"}, stuck]


def run(tmp_path: Path, probe_body: str, conf: list[dict]) -> tuple[subprocess.CompletedProcess, Path, Path]:
    path = tmp_path / "witnesses.json"
    path.write_text(json.dumps(conf, indent=2) + "\n")
    probe = tmp_path / "probe.sh"
    probe.write_text("#!/usr/bin/env bash\ncp \"$1\" \"" + str(tmp_path / "asked.json") + "\"\n" + probe_body + "\n")
    probe.chmod(0o755)
    notify = tmp_path / "notify.sh"
    notify.write_text("#!/usr/bin/env bash\nprintf '%s' \"$1\" > \"" + str(tmp_path / "message.txt") + "\"\n")
    notify.chmod(0o755)
    env = {**os.environ, "HISTOR_WITNESSES_FILE": str(path), "HISTOR_WITNESS_RESUME_PROBE": str(probe),
           "HISTOR_NOTIFY": str(notify)}
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60), path, tmp_path


def test_a_witness_that_still_refuses_stays_paused(tmp_path):
    done, conf, d = run(tmp_path, "echo 'stuck.test/w: 422: invalid consistency proof' >&2; exit 1", entries())
    assert done.returncode == 0, done.stderr
    assert "stuck.test/w: still paused (stuck.test/w: 422: invalid consistency proof)" in done.stdout
    assert json.loads(conf.read_text()) == entries()
    assert not (d / "message.txt").exists() and not list(d.glob("witnesses.json.before-resume-*"))
    # The witness is asked without its pause and without its minimum interval: this is the one request of the day.
    assert json.loads((d / "asked.json").read_text()) == [
        {"name": "stuck.test/w", "vkey": "stuck.test/w+abcd1234+BAAA", "url": "http://stuck.test"}]


def test_a_run_with_nothing_to_sign_is_not_taken_for_a_cosignature(tmp_path):
    done, conf, d = run(tmp_path, "exit 0", entries())
    assert done.returncode == 0 and "stuck.test/w: still paused" in done.stdout
    assert json.loads(conf.read_text()) == entries()


def test_a_cosignature_ends_the_pause_and_tells_the_operator(tmp_path):
    done, conf, d = run(tmp_path, "echo '— stuck.test/w c2lnbmF0dXJl'; echo 'stored 1 cosignature line(s) at size 9' >&2",
                        entries())
    assert done.returncode == 0, done.stderr
    assert "stuck.test/w: cosigned; pause removed" in done.stdout
    assert json.loads(conf.read_text()) == entries(paused=False)          # the other entry and the interval are untouched
    kept = list(d.glob("witnesses.json.before-resume-*"))
    assert len(kept) == 1 and json.loads(kept[0].read_text()) == entries()
    message = (d / "message.txt").read_text()
    assert "witness stuck.test/w takes the log again" in message and "witnesses.staging.json" in message


def test_nothing_is_asked_when_no_witness_is_paused(tmp_path):
    done, conf, d = run(tmp_path, "exit 1", entries(paused=False))
    assert done.returncode == 0 and "no witness is paused" in done.stdout
    assert not (d / "asked.json").exists()
