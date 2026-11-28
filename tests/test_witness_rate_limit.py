"""witness-submit and a witness that answers 429: left alone for a while, not a failure of the run."""

from __future__ import annotations

import base64
import json
import time

import httpx
import pytest

from histor import cosign_cli

ROOT = base64.b64encode(b"\x01" * 32).decode()
SIG = base64.b64encode(b"\x00" * 68).decode()
REAL_CLIENT = httpx.Client
NOTE = f"example.org/log\n5\n{ROOT}\n\n— example.org/log {SIG}\n"


def run(monkeypatch, tmp_path, witness, retry_after=None):
    """main() against a log serving NOTE and one witness answering ``witness(request)``; returns (code, state, calls)."""
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/checkpoint":
            return httpx.Response(200, text=NOTE)
        calls.append(str(request.url))
        return witness(request)

    monkeypatch.setattr(cosign_cli.httpx, "Client", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    state = tmp_path / "state.json"
    code = cosign_cli.main(["--log", "http://log.test", "--witness", "http://w.test", "--state", str(state)])
    return code, json.loads(state.read_text()), calls


def test_429_is_not_a_failure_and_holds_the_witness_for_retry_after(monkeypatch, tmp_path, capsys):
    code, state, calls = run(monkeypatch, tmp_path,
                             lambda r: httpx.Response(429, text="rate limit of 144 requests per day exceeded",
                                                      headers={"Retry-After": "7200"}))
    assert code == 0 and len(calls) == 1
    held = state["http://w.test#retry-after"]
    assert 7200 - 5 <= held - time.time() <= 7200
    assert "429 (rate limit of 144 requests per day exceeded); not asked for 120 min" in capsys.readouterr().err

    # the next run does not ask that witness at all while the hold lasts
    code, state, calls = run(monkeypatch, tmp_path, lambda r: pytest.fail("asked a held witness"))
    assert code == 0 and calls == [] and state["http://w.test#retry-after"] == held
    assert "rate-limited this log; not asked until" in capsys.readouterr().err


def test_429_without_retry_after_holds_six_hours_and_bounds_hold(monkeypatch, tmp_path):
    _, state, _ = run(monkeypatch, tmp_path, lambda r: httpx.Response(429, text="slow down"))
    assert 6 * 3600 - 5 <= state["http://w.test#retry-after"] - time.time() <= 6 * 3600
    assert cosign_cli.retry_after_seconds("5") == 600
    assert cosign_cli.retry_after_seconds("999999") == 24 * 3600
    assert cosign_cli.retry_after_seconds("Wed, 21 Oct 2026 07:28:00 GMT") == 6 * 3600


def test_an_expired_hold_is_dropped_and_the_witness_asked_again(monkeypatch, tmp_path):
    (tmp_path / "state.json").write_text(json.dumps({"http://w.test#retry-after": int(time.time()) - 1}))
    code, state, calls = run(monkeypatch, tmp_path, lambda r: httpx.Response(500, text="broken"))
    assert len(calls) == 1 and code == 1  # other refusals still fail the run
    assert "http://w.test#retry-after" not in state


def test_a_witness_with_a_minimum_interval_is_left_out_of_the_runs_in_between(monkeypatch, tmp_path, capsys):
    """A witness that follows the log itself answers the first request of every push with 409, so a cosignature costs
    two requests; asked on every 15-minute run that is 144 a day with the refusals, its limit. Asked every second
    run it is 96."""
    from histor.checkpoint import COSIGNATURE_V1_TYPE, VerifierKey
    from histor.checkpoint import vkey as make_vkey

    key = make_vkey("w.test/w", COSIGNATURE_V1_TYPE, b"\x02" * 32)
    line = base64.b64encode(VerifierKey.parse(key).key_id + b"\x00" * 72).decode()
    calls = []
    held = {"size": 3}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/checkpoint":
            return httpx.Response(200, text=NOTE)
        if request.url.path == "/api/v1/log/proof/consistency":
            return httpx.Response(200, json={"proof": []})
        calls.append(request.content.decode().split("\n", 1)[0])
        if not request.content.startswith(f"old {held['size']}\n".encode()):
            return httpx.Response(409, text=f"{held['size']}\n")
        return httpx.Response(200, text=f"— w.test/w {line}\n")

    monkeypatch.setattr(cosign_cli.httpx, "Client", lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(cosign_cli, "verify_cosignature", lambda *a, **k: 1)
    conf = tmp_path / "w.json"
    conf.write_text(json.dumps([{"vkey": key, "url": "http://w.test", "min_interval_s": 1500}]))
    state = tmp_path / "state.json"
    args = ["--log", "http://log.test", "--witnesses-file", str(conf), "--state", str(state)]
    clock = {"now": 1_795_800_000}
    monkeypatch.setattr(cosign_cli.time, "time", lambda: clock["now"])

    assert cosign_cli.main(args) == 0
    assert calls == ["old 0", "old 3"], "the witness had moved on: 409, then the request that is cosigned"
    assert "holds size 3" in capsys.readouterr().err
    saved = json.loads(state.read_text())
    assert saved["http://w.test"] == 5 and saved["http://w.test#asked"] == clock["now"]

    calls.clear()
    clock["now"] += 900 - 55  # the next run, a little early
    assert cosign_cli.main(args) == 0 and calls == []
    assert "left out of this run" in capsys.readouterr().err
    clock["now"] += 900 + 40  # the run after it: 1,785 s after the first
    held["size"] = 5
    assert cosign_cli.main(args) == 0 and calls == ["old 5"]

    for bad in (-1, 90000, "600", True, 1.5):
        conf.write_text(json.dumps([{"vkey": key, "url": "http://w.test", "min_interval_s": bad}]))
        with pytest.raises(ValueError):
            cosign_cli.load_witnesses(conf)
    conf.write_text(json.dumps([{"vkey": key, "url": "http://w.test"}]))
    assert cosign_cli.load_witnesses(conf)[0].min_interval == 0
