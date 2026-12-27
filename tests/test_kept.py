"""histor.kept: a slow value nobody waits for twice."""
import threading
import time

from histor.kept import Kept


def _wait(condition, seconds=5.0):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.005)


def test_the_first_callers_share_one_making():
    calls, gate = [], threading.Event()

    def make():
        calls.append(1)
        gate.wait(5)
        return len(calls)
    kept = Kept("t", 3600, make)
    got = []
    threads = [threading.Thread(target=lambda: got.append(kept.get())) for _ in range(4)]
    for t in threads:
        t.start()
    _wait(lambda: calls)
    gate.set()
    for t in threads:
        t.join(5)
    assert got == [1, 1, 1, 1] and len(calls) == 1
    assert kept.get() == 1 and len(calls) == 1


def test_an_old_value_is_returned_at_once_while_the_next_is_made():
    calls, gate = [], threading.Event()

    def make():
        calls.append(1)
        if len(calls) > 1:
            gate.wait(5)
        return len(calls)
    kept = Kept("t", 0, make, retry_s=0)           # every value is old at once
    assert kept.get() == 1
    started = time.monotonic()
    assert kept.get() == 1 and kept.get() == 1     # the second making is held at the gate
    assert time.monotonic() - started < 1
    _wait(lambda: len(calls) == 2)
    assert not kept.refresh_in_background()        # one making at a time
    gate.set()
    _wait(lambda: kept.get() >= 2)


def test_a_failed_refresh_keeps_the_old_value_and_waits_before_the_next_try():
    calls = []

    def make():
        calls.append(1)
        if len(calls) > 1:
            raise RuntimeError("database away")
        return "first"
    kept = Kept("t", 0, make, retry_s=3600)
    assert kept.get() == "first"
    assert kept.get() == "first"
    _wait(lambda: len(calls) == 2)
    _wait(lambda: not kept._making.locked())
    assert kept.get() == "first" and kept.get() == "first"
    time.sleep(0.05)
    assert len(calls) == 2                         # not retried within retry_s


def test_a_value_made_at_start_serves_the_first_reader():
    kept = Kept("t", 3600, lambda: "made")
    assert kept.refresh_in_background()
    assert kept.get() == "made"


def test_a_failed_first_making_is_the_callers_error_and_the_next_caller_tries_again():
    calls = []

    def make():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("no")
        return "second"
    kept = Kept("t", 3600, make)
    try:
        kept.get()
    except RuntimeError:
        pass
    else:
        raise AssertionError("the error was swallowed")
    assert kept.get() == "second"
