"""Adaptive remote checks must keep running while package planning/sandboxes are busy."""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest

from histor.remote_schedule import RemoteSchedule, after, spread
from histor.service import remote_worker
from tests.conftest import make_target, tool
from tests.test_packages import FakePackages, package_target


def enable(world):
    s = world["services"]
    # Exact cadences here; the spread of good reads has its own test.
    s.settings = s.crawler.settings = replace(s.settings, remote_interval_s=21600, crawl_min_gap_s=0,
                                              remote_spread_pct=0)
    s.crawler.remote_schedule = RemoteSchedule(s.store, s.settings)
    return s


def test_admin_resume_can_leave_remotes_on_the_independent_schedule(world, monkeypatch):
    from fastapi.testclient import TestClient

    from histor.app import create_app

    s = enable(world)
    seen = []
    monkeypatch.setattr("histor.app.crawl_in_background", lambda _s, **kwargs: seen.append(kwargs) or True)
    client = TestClient(create_app(s))
    headers = {"x-histor-operator": "t" * 32}
    assert client.post("/api/v1/admin/crawl?include_remote=false", headers=headers).status_code == 202
    assert client.post("/api/v1/admin/crawl", headers=headers).status_code == 202
    assert seen == [{"include_remote": False}, {"include_remote": True}]


def state(s, target):
    with s.store.db.read() as tx:
        return tx.one("SELECT * FROM remote_schedule WHERE target_id=?", (target.id,))


def test_independent_checks_detect_changes_and_accelerate_then_expire(world):
    s = enable(world)
    target = make_target("io.example/live", "/a")
    world["targets"].append(target)
    world["mcp"].tools["/a"] = [tool("a")]
    baseline = s.crawler.run(include_remote=False)
    assert baseline["attempted"] == 0
    assert s.store.target(target.id)["last_attempt"] is None
    assert s.crawler.poll_remote()["attempted"] == 1
    full_run = s.store.last_run()
    assert s.crawler.poll_remote() is None  # not due, even if a tool changes now
    for name in ("b", "c"):
        world["clock"].advance(hours=6)
        world["mcp"].tools["/a"] = [tool(name)]
        assert s.crawler.poll_remote()["changes"] == 1
    assert state(s, target)["next_due"] == after(world["clock"](), 1800)
    assert state(s, target)["last_gap_s"] == 21600
    assert s.store.last_run()["id"] == full_run["id"]
    assert s.store.last_successful_run()["id"] == full_run["id"]
    assert s.store.last_run(kind="remote")["stats"]["changes"] == 1
    # A new scheduler object sees the same due time after a restart.
    assert not RemoteSchedule(s.store, s.settings).due(world["clock"](), 20)
    world["clock"].advance(minutes=30)
    world["mcp"].tools["/a"] = [tool("d")]
    assert s.crawler.poll_remote()["changes"] == 1
    assert state(s, target)["last_gap_s"] == 1800
    assert s.store.target(target.id)["changes"] == 3
    world["clock"].advance(days=8)
    s.crawler.poll_remote()
    assert state(s, target)["hot_until"] is None
    assert state(s, target)["next_due"] == after(world["clock"](), 21600)


def test_a_mass_host_keeps_the_normal_interval_however_often_it_changes(world):
    """2026-12-15: one gateway's 2,075 endpoints were all "hot" (read every 30 minutes), 4,150 reads an hour against
    the ~700 the per-host cap allows, and kept 2,000 reads overdue. Above remote_hot_host_max a host is never hot."""
    s = enable(world)
    s.settings = s.crawler.settings = replace(s.settings, remote_hot_host_max=1)
    s.crawler.remote_schedule = RemoteSchedule(s.store, s.settings)
    a, b = make_target("io.example/a", "/a"), make_target("io.example/b", "/b")  # one host, 127.0.0.1
    world["targets"].extend([a, b])
    world["mcp"].tools["/a"], world["mcp"].tools["/b"] = [tool("a")], [tool("b")]
    s.crawler.run(include_remote=False)  # the harvest puts both on the schedule
    assert s.crawler.poll_remote()["attempted"] == 2
    for name in ("x", "y"):
        world["clock"].advance(hours=6)
        world["mcp"].tools["/a"] = [tool(name)]
        assert s.crawler.poll_remote()["changes"] == 1
    assert state(s, a)["hot_until"] is None
    assert state(s, a)["next_due"] == after(world["clock"](), 21600)
    # The same history on a host under the limit makes the endpoint hot on its next change.
    s.settings = s.crawler.settings = replace(s.settings, remote_hot_host_max=50)
    s.crawler.remote_schedule = RemoteSchedule(s.store, s.settings)
    world["clock"].advance(hours=6)
    world["mcp"].tools["/a"] = [tool("z")]
    assert s.crawler.poll_remote()["changes"] == 1
    assert state(s, a)["hot_until"] is not None
    assert state(s, a)["next_due"] == after(world["clock"](), 1800)


def test_mass_hosts_are_recounted_every_ten_minutes_not_on_every_read(world):
    s = enable(world)
    s.settings = s.crawler.settings = replace(s.settings, remote_hot_host_max=1)
    sched = RemoteSchedule(s.store, s.settings)
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        tx.execute("INSERT INTO remote_schedule(target_id, host, next_due) VALUES(?, ?, ?)", ("t1", "big.example", now))
        assert sched.mass_hosts(tx, now) == frozenset()
        tx.execute("INSERT INTO remote_schedule(target_id, host, next_due) VALUES(?, ?, ?)", ("t2", "big.example", now))
        assert sched.mass_hosts(tx, after(now, 599)) == frozenset()  # still the count of `now`
        assert sched.mass_hosts(tx, after(now, 600)) == {"big.example"}
    off = RemoteSchedule(s.store, replace(s.settings, remote_hot_host_max=0))
    with s.store.db.read() as tx:
        assert off.mass_hosts(tx, now) == frozenset()


def test_rate_limit_pauses_the_host_and_errors_back_off_durably(world):
    s = enable(world)
    a, b = make_target("io.example/a", "/a"), make_target("io.example/b", "/b")
    other = replace(make_target("io.other/c", "/c"), endpoint="https://other.example/c")
    world["targets"].extend([a, b, other])
    s.crawler.run(include_remote=False)
    queue = s.crawler.remote_schedule
    now = world["clock"]()
    queue.record(a.id, now, "http-429")
    assert {t.id for t in queue.due(now, 20)} == {other.id}
    world["clock"].advance(hours=6)
    assert {t.id for t in queue.due(world["clock"](), 20)} == {a.id, b.id, other.id}
    queue.record(a.id, world["clock"](), "http-429")
    assert state(s, a)["next_due"] == after(world["clock"](), 43200)
    queue.record(other.id, now, "timeout")
    queue.record(other.id, after(now, 21600), "timeout")
    assert state(s, other)["next_due"] == after(now, 21600 + 43200)
    queue.record(other.id, after(now, 64800), "ok")
    assert state(s, other)["failures"] == 0


@pytest.mark.parametrize("independent", [True, False])
def test_completed_remote_is_saved_while_another_endpoint_is_still_waiting(world, independent):
    s = enable(world)
    fast, slow = make_target("io.example/fast", "/fast"), make_target("io.example/slow", "/slow")
    world["targets"].extend([fast, slow])
    world["mcp"].tools.update({"/fast": [tool("fast")], "/slow": [tool("slow")]})
    s.crawler.run(include_remote=False)
    world["clock"].advance(hours=1)
    entered, release, saved = threading.Event(), threading.Event(), threading.Event()
    original_reader = s.crawler.reader.list_tools
    original_commit = s.crawler._commit

    def read(url):
        if url.endswith("/slow"):
            entered.set()
            assert release.wait(10)
        return original_reader(url)

    def commit(p, *args, **kwargs):
        # The observation and its schedule update commit together (0.14.13): saved once that transaction is done.
        result = original_commit(p, *args, **kwargs)
        if p.target.id == fast.id:
            saved.set()
        return result

    s.crawler.reader.list_tools = read
    s.crawler._commit = commit
    errors, results = [], []

    def run():
        try:
            results.append(s.crawler.poll_remote() if independent else s.crawler.run())
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=run)
    worker.start()
    try:
        assert entered.wait(5)
        assert saved.wait(5), "the completed response waited for the slow server"
        assert worker.is_alive()
        assert s.store.target(fast.id)["last_status"] == "ok"
        assert s.store.target(slow.id)["last_attempt"] is None
    finally:
        release.set()
        worker.join(10)
    assert not worker.is_alive() and not errors
    assert results[0]["attempted"] == 2 and results[0]["statuses"] == {"ok": 2}
    assert s.store.target(slow.id)["last_status"] == "ok"


@pytest.mark.parametrize("normal_interval", [21600, 172800])
def test_rate_limit_never_shortens_normal_interval_even_for_frequent_servers(world, normal_interval):
    s = enable(world)
    s.crawler.remote_schedule.settings = replace(s.settings, remote_interval_s=normal_interval)
    target = make_target("io.example/frequent", "/a")
    world["targets"].append(target)
    s.crawler.run(include_remote=False)
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        for offset in (60, 120):
            tx.execute("INSERT INTO changes(target_id, observed_at, summary) VALUES(?, ?, '{}')",
                       (target.id, after(now, -offset)))
    for _ in range(3):
        s.crawler.remote_schedule.record(target.id, now, "http-429")
        assert state(s, target)["hot_until"] is not None
        assert state(s, target)["next_due"] >= after(now, normal_interval)


def test_package_planning_does_not_block_remote_worker(world):
    s = enable(world)
    remote = make_target("io.example/live", "/a")
    world["targets"].extend([remote, package_target()])
    world["mcp"].tools["/a"] = [tool("live")]
    entered, release, observed = threading.Event(), threading.Event(), threading.Event()
    fake = FakePackages()
    original_plan = s.crawler._cycle_packages

    def slow_plan(*args, **kwargs):
        entered.set()
        assert release.wait(5)
        return original_plan(*args, **kwargs)

    s.crawler._cycle_packages = slow_plan
    s.crawler.packages = fake
    original_commit = s.crawler._commit

    def commit(*args, **kwargs):
        result = original_commit(*args, **kwargs)
        observed.set()
        return result

    s.crawler._commit = commit
    errors = []

    def crawl():
        try:
            s.crawler.run(include_remote=False)
        except BaseException as exc:
            errors.append(exc)

    baseline = threading.Thread(target=crawl)
    worker = threading.Thread(target=remote_worker, args=(s,), kwargs={"idle_wait": 0.01})
    baseline.start()
    try:
        assert entered.wait(5)
        worker.start()
        assert observed.wait(5), "remote observation waited for package planning"
        assert baseline.is_alive()
        assert s.store.target(remote.id)["last_status"] == "ok"
    finally:
        s.stop.set()
        release.set()
        baseline.join(5)
        if worker.ident:
            worker.join(5)
    assert not errors
    assert not baseline.is_alive() and not worker.is_alive()


def test_remote_runs_do_not_skip_targets_in_a_resumed_full_crawl(world):
    s = enable(world)
    target = make_target("io.example/live", "/a")
    world["targets"].append(target)
    world["mcp"].tools["/a"] = [tool("a")]
    s.crawler.run(include_remote=False)
    since = world["clock"]()
    s.crawler.poll_remote()
    assert target.id not in s.store.attempted_since(since)
    assert s.store.cycle_totals(since)["attempted"] == 0


def test_skipped_delisted_and_packages_are_not_polled(world):
    s = enable(world)
    a = make_target("io.example/live", "/a")
    world["targets"].extend([a, make_target("io.example/skip", "/skip", skip="unsupported"), package_target()])
    s.crawler._sync_targets(world["targets"], world["clock"]())
    assert [t.id for t in s.crawler.remote_schedule.due(world["clock"](), 20)] == [a.id]
    world["clock"].advance(hours=1)
    s.crawler._sync_targets([], world["clock"]())
    assert not s.crawler.remote_schedule.due(world["clock"](), 20)


def test_new_opt_out_takes_effect_without_a_harvest_and_does_not_stall_the_queue(world):
    s = enable(world)
    target = make_target("io.example/live", "/a")
    world["targets"].append(target)
    world["mcp"].tools["/a"] = [tool("a")]
    s.crawler.run(include_remote=False)
    s.settings.opt_out_path.write_text("127.0.0.1\n")
    assert s.crawler.poll_remote() == {"attempted": 0}
    assert not world["mcp"].calls
    assert s.crawler.poll_remote() is None
    assert s.store.target(target.id)["skip_reason"] == "operator-opt-out"


def test_classifier_budget_is_shared_by_short_runs_and_survives_restart(world):
    from tests.test_classifier import make

    s = enable(world)
    s.crawler.settings = replace(s.crawler.settings, classifier_max_per_crawl=1)
    calls = []
    s.crawler.classifier = make([], calls)
    a = make_target("io.example/live", "/a")
    world["targets"].append(a)
    world["mcp"].tools["/a"] = [tool("a")]
    s.crawler.run(include_remote=False)
    s.crawler.poll_remote()
    assert len(calls) == 1
    world["clock"].advance(hours=6)
    world["mcp"].tools["/a"] = [tool("b")]
    s.crawler.poll_remote()
    assert len(calls) == 1
    with s.store.db.read() as tx:
        assert tx.one("SELECT used FROM classifier_daily_budget")["used"] == 1
    world["clock"].advance(days=1)
    s.crawler.poll_remote()
    assert len(calls) == 2


def test_remote_lane_signs_heads_at_most_every_interval_and_when_the_queue_runs_dry(world):
    s = enable(world)
    s.settings = s.crawler.settings = replace(s.settings, remote_publish_every_s=3600)
    for i in range(2):
        world["targets"].append(make_target(f"io.example/r{i}", f"/r{i}"))
        world["mcp"].tools[f"/r{i}"] = [tool(f"t{i}")]
    s.crawler.run(include_remote=False)
    signed = []
    original = s.crawler.logbook.publish_sth
    s.crawler.logbook.publish_sth = lambda **kw: signed.append(1) or original(**kw)
    now = world["clock"]()
    for t in world["targets"]:
        with s.store.db.transaction() as tx:
            tx.execute("UPDATE remote_schedule SET next_due=? WHERE target_id=?", (after(now, -60), t.id))
    first = s.crawler.poll_remote()
    assert first and first.get("tree_size") and len(signed) == 1
    for t in world["targets"]:
        with s.store.db.transaction() as tx:
            tx.execute("UPDATE remote_schedule SET next_due=? WHERE target_id=?", (after(now, -60), t.id))
    second = s.crawler.poll_remote()
    assert second and second.get("head_deferred") and len(signed) == 1
    assert s.crawler.flush_remote_head() is not None and len(signed) == 2
    assert s.crawler.flush_remote_head() is None and len(signed) == 2  # nothing deferred any more


def test_a_slow_off_host_wal_receiver_costs_seconds_not_a_minute(world, monkeypatch):
    import histor.service as service
    from histor.logbook import WalDurabilityError

    s = enable(world)
    calls, waits = [], []

    def poll():
        calls.append(1)
        if len(calls) == 1:
            raise WalDurabilityError("off-host WAL receiver slot has not flushed through 0/1")
        s.stop.set()
        return None

    monkeypatch.setattr(s.crawler, "poll_remote", poll)
    monkeypatch.setattr(s.crawler, "flush_remote_head", lambda: None)
    real_wait = s.stop.wait
    monkeypatch.setattr(s.stop, "wait", lambda t: waits.append(t) or real_wait(0))
    remote_worker(s, idle_wait=30.0)
    assert len(calls) == 2 and waits[0] == service.WAL_RETRY_WAIT_S


@pytest.mark.parametrize("seed", range(6))
def test_due_from_a_prefix_gives_the_whole_queue_batch(world, seed):
    """The prefix query (2026-12-13) must choose exactly what the former whole-queue ranking chose."""
    import random

    s = enable(world)
    rng = random.Random(seed)
    now = "2026-12-13T08:00:00Z"
    hosts = ["big.example"] + [f"h{i}.example" for i in range(40)]
    with s.store.db.transaction() as tx:
        for i in range(900):
            # One host owns the front of the queue, as a registry hosting thousands of servers can.
            host = "big.example" if i < 300 else rng.choice(hosts)
            tid = f"t{i:04d}"
            delisted = 1 if rng.random() < 0.05 else 0
            skip = "opt-out" if rng.random() < 0.05 else None
            transport = "streamable-http" if rng.random() < 0.97 else "sse"
            tx.execute("INSERT INTO targets(id, name, endpoint, transport, registry, first_listed, last_listed, "
                       "delisted, skip_reason) VALUES(?, ?, ?, ?, 'official', ?, ?, ?, ?)",
                       (tid, f"io.example/{tid}", f"https://{host}/mcp/{tid}", transport, now, now, delisted, skip))
            due = after(now, -60 * (1000 - i) if i < 300 else -rng.randint(-3600, 86400))
            hot = after(now, 3600) if rng.random() < 0.1 else (after(now, -60) if rng.random() < 0.1 else None)
            tx.execute("INSERT INTO remote_schedule(target_id, host, next_due, hot_until) VALUES(?, ?, ?, ?)",
                       (tid, host, due, hot))
        for host in rng.sample(hosts[1:], 5):
            until = after(now, 600) if rng.random() < 0.5 else after(now, -600)
            tx.execute("INSERT INTO remote_host_backoff(host, until_at) VALUES(?, ?)", (host, until))
    schedule = s.crawler.remote_schedule
    for limit in (1, 7, 24, 48, 400):
        got = [t.id for t in schedule.due(now, limit)]
        assert got == schedule._due_reference(now, limit), (seed, limit)
    # A tiny first prefix (inside big.example's 300 rows) must widen to the same answer.
    schedule.FIRST_PREFIX, schedule.PREFIX_PER_ROW = 4, 1
    widened = []
    original = schedule._due_from_prefix
    schedule._due_from_prefix = lambda n, lim, p: widened.append(p) or original(n, lim, p)
    for limit in (7, 48):
        widened.clear()
        assert [t.id for t in schedule.due(now, limit)] == schedule._due_reference(now, limit)
        assert limit < 48 or len(widened) > 1, widened  # four rows can never fill a batch of 48


def test_good_reads_spread_and_backoffs_keep_their_floors(world):
    s = enable(world)
    s.settings = s.crawler.settings = replace(s.settings, remote_spread_pct=10)
    queue = s.crawler.remote_schedule = RemoteSchedule(s.store, s.settings)
    targets = [make_target(f"io.example/s{i}", f"/s{i}") for i in range(40)]
    world["targets"].extend(targets)
    s.crawler.run(include_remote=False)
    now = world["clock"]()
    for t in targets:
        queue.record(t.id, now, "ok")
    due = sorted(state(s, t)["next_due"] for t in targets)
    assert after(now, 19440) <= due[0] and due[-1] <= after(now, 23760)  # 6 h ± 10 %
    assert len(set(due)) > 30  # one burst of reads no longer comes due as one burst
    # The same read always gets the same time; the next read of a server another.
    assert spread(21600, 10, targets[0].id, now) == spread(21600, 10, targets[0].id, now)
    assert spread(21600, 10, targets[0].id, now) != spread(21600, 10, targets[0].id, after(now, 21600))
    assert spread(21600, 0, targets[0].id, now) == 21600
    # A rate limit still never comes back sooner than the cadence.
    queue.record(targets[0].id, now, "http-429")
    assert state(s, targets[0])["next_due"] == after(now, 21600)


@pytest.mark.parametrize("run_s, read", [(60, 5), (0, 2)])
def test_a_run_keeps_its_read_pool_fed_until_its_budget(world, run_s, read):
    # All five share one host, so each call of due() hands out at most crawl_per_host (2) of them, and the two in
    # flight hold that host's places: a fed run must keep asking as reads settle, and never take a target twice.
    s = enable(world)
    targets = [make_target(f"io.example/t{i}", f"/t{i}") for i in range(5)]
    world["targets"].extend(targets)
    for i in range(5):
        world["mcp"].tools[f"/t{i}"] = [tool(f"t{i}")]
    s.crawler.run(include_remote=False)
    world["clock"].advance(hours=7)
    s.settings = s.crawler.settings = replace(s.settings, remote_run_s=run_s, crawl_workers=1)
    calls = len(world["mcp"].calls)
    stats = s.crawler.poll_remote()
    assert stats["attempted"] == read and sum(stats["statuses"].values()) == read
    lists = [c for c in world["mcp"].calls[calls:] if "tools/list" in str(c)]
    assert len(lists) == read and len({str(c) for c in lists}) == read
    with s.store.db.read() as tx:
        fresh = tx.one("SELECT COUNT(*) AS n FROM remote_schedule WHERE next_due>?", (world["clock"](),))["n"]
    assert fresh == read


def test_a_long_run_signs_heads_while_it_reads(world):
    s = enable(world)
    for i in range(4):
        world["targets"].append(make_target(f"io.example/t{i}", f"/t{i}"))
        world["mcp"].tools[f"/t{i}"] = [tool(f"t{i}")]
    s.crawler.run(include_remote=False)
    s.settings = s.crawler.settings = replace(s.settings, remote_run_s=60, crawl_workers=1, remote_publish_every_s=0)
    assert s.crawler.poll_remote()["attempted"] == 4  # first readings
    world["mcp"].tools["/t0"] = [tool("t0", "changed")]  # one change, so the next run appends a leaf
    world["clock"].advance(hours=7)
    published = []
    original = s.crawler._publish_remote_head
    s.crawler._publish_remote_head = lambda: published.append(1) or original()
    stats = s.crawler.poll_remote()
    assert stats["attempted"] == 4 and stats["changes"] == 1
    assert len(published) >= 2  # during the run, and at its end


def test_a_read_and_its_schedule_commit_together(world):
    s = enable(world)
    good, bad = make_target("io.example/good", "/good"), make_target("io.example/bad", "/bad")
    world["targets"].extend([good, bad])
    world["mcp"].tools["/good"] = [tool("good")]
    world["mcp"].status["/bad"] = 500
    s.crawler.run(include_remote=False)
    separate = []
    original = s.crawler.remote_schedule.record
    s.crawler.remote_schedule.record = lambda *a: separate.append(a) or original(*a)
    stats = s.crawler.poll_remote()
    assert stats["attempted"] == 2
    assert separate == []  # both the good and the failed read updated the schedule in their own transaction
    assert state(s, good)["next_due"] == after(world["clock"](), 21600) and state(s, good)["failures"] == 0
    assert state(s, bad)["failures"] == 1


@pytest.mark.parametrize("status, second", [("http-401", 86400), ("robots-disallowed", 43200)])
def test_a_login_or_robots_refusal_is_asked_weekly_after_three_in_a_row(world, status, second):
    # 2026-12-19: 15,416 endpoints wanted a login and 13,353 were closed by robots.txt, each asked again every day.
    s = enable(world)
    target = make_target("io.example/refuses", "/r")
    world["targets"].append(target)
    s.crawler.run(include_remote=False)
    queue = s.crawler.remote_schedule
    t0 = world["clock"]()
    queue.record(target.id, t0, status)
    t1 = state(s, target)["next_due"]
    queue.record(target.id, t1, status)
    assert state(s, target)["next_due"] == after(t1, second)  # the first two refusals keep the usual backoff
    t2 = state(s, target)["next_due"]
    queue.record(target.id, t2, status)
    assert state(s, target)["next_due"] == after(t2, 604800)
    queue.record(target.id, after(t2, 604800), "ok")
    assert state(s, target)["failures"] == 0 and state(s, target)["next_due"] == after(t2, 604800 + 21600)


def test_other_failures_and_a_zero_setting_keep_the_daily_cap(world):
    s = enable(world)
    s.settings = s.crawler.settings = replace(s.settings, remote_refused_interval_s=0)
    queue = s.crawler.remote_schedule = RemoteSchedule(s.store, s.settings)
    login, gone = make_target("io.example/login", "/l"), make_target("io.example/gone", "/g")
    world["targets"].extend([login, gone])
    s.crawler.run(include_remote=False)
    now = world["clock"]()
    for _ in range(4):
        queue.record(login.id, now, "http-401")
        queue.record(gone.id, now, "dns")
    assert state(s, login)["next_due"] == after(now, 86400)
    assert state(s, gone)["next_due"] == after(now, 86400)


def test_stats_average_gaps_over_readable_endpoints_and_count_failures_by_status(world):
    # The mean gap read "15 hours" while readable endpoints were read every 6.0 hours (2026-12-19).
    s = enable(world)
    good, login = make_target("io.example/good", "/g"), make_target("io.example/login", "/l")
    world["targets"].extend([good, login])
    s.crawler.run(include_remote=False)
    queue = s.crawler.remote_schedule
    t0 = world["clock"]()
    queue.record(good.id, t0, "ok")
    queue.record(good.id, after(t0, 21600), "ok")
    queue.record(login.id, t0, "http-401")
    queue.record(login.id, after(t0, 86400), "http-401")
    with s.store.db.transaction() as tx:
        tx.execute("UPDATE targets SET last_status='http-401' WHERE id=?", (login.id,))
    st = queue.stats(after(t0, 86400))
    assert st["lastGapMeanSeconds"] == 21600 and st["lastGapMaxSeconds"] == 21600
    assert st["failing"] == {"total": 1, "byStatus": {"http-401": 1}}
    assert st["readable"] == st["scheduled"] - 1
