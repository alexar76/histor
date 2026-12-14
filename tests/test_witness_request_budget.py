from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from awr import SigningKey

from histor import merkle
from histor.checkpoint import sign_checkpoint
from histor.cosign_cli import BudgetExhausted, RequestBudget, WitnessTarget, submit_one


def test_witness_budget_is_shared_by_runs_and_rolls_over(tmp_path, monkeypatch):
    path = tmp_path / "requests.sqlite"
    origin, target = "successor.example/log", "https://witness.example"
    now = 100000.875
    monkeypatch.setattr("histor.cosign_cli.time.time", lambda: now)

    def claim(_):
        try:
            RequestBudget(path, 96).claim(origin, target)
        except BudgetExhausted:
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as runs:
        assert sum(runs.map(claim, range(112))) == 96
    now += 86399.75
    assert not claim(None)
    RequestBudget(path, 96).claim(origin, "https://other.example")
    now += 0.25
    assert claim(None)


def test_witness_409_retry_requires_another_budget_claim(tmp_path):
    origin = "successor.example/log"
    note = sign_checkpoint(SigningKey.from_seed(bytes(32)), origin, 0, merkle.EMPTY_ROOT)
    target = WitnessTarget("https://witness.example")
    calls = []

    def witness(request):
        calls.append(request)
        return httpx.Response(409, text="0")

    budget = RequestBudget(tmp_path / "requests.sqlite", 1)
    with httpx.Client(transport=httpx.MockTransport(witness)) as client:
        with pytest.raises(BudgetExhausted):
            submit_one(client, "https://successor.example", note, target, 0, budget=budget)
    assert len(calls) == 1
