"""A successor log published under the original's public base (histor-tlog/2 §3.4, HISTOR 0.14.17).

Log v2 (origin logs.modelmarket.dev/log/v2) takes over histor.modelmarket.dev's pages and API. Its checkpoint and
tiles stay where its origin says, its witness stays with the original instance, and a server's record points to the
server's earlier history in the predecessor log.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from histor.app import create_app
from histor.config import load_settings
from histor.lineage import PREDECESSOR, record, verify_checkpoint
from tests.conftest import make_target, tool
from tests.test_lineage import OLD, OLD_VKEY, WITNESS_VKEYS, final_checkpoint

PUBLIC = "https://histor.example.com"
ORIGIN = "logs.example.com/log/v2"


@pytest.fixture
def successor_env(monkeypatch):
    monkeypatch.setenv("HISTOR_PUBLIC_BASE", PUBLIC)
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", ORIGIN)
    monkeypatch.setenv("HISTOR_WITNESS", "0")
    monkeypatch.setenv("HISTOR_PREDECESSOR_BASE", PUBLIC + "/log/")


def test_the_log_path_follows_the_origin_not_the_public_base(monkeypatch, tmp_path):
    monkeypatch.setenv("HISTOR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HISTOR_PUBLIC_BASE", PUBLIC)
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", ORIGIN)
    s = load_settings()
    assert s.log_path == "/log/v2" and s.log_url == "https://logs.example.com/log/v2"
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", "histor.example.com/log")
    s = load_settings()
    assert s.log_path == "/log" and s.log_url == PUBLIC + "/log"
    monkeypatch.delenv("HISTOR_LOG_ORIGIN")
    s = load_settings()  # the default origin: the public host + /log, as before
    assert s.checkpoint_origin == "histor.example.com/log" and s.log_path == "/log"
    assert s.witness_enabled is True and s.predecessor_base == ""


def test_issuer_and_tiles_of_a_successor_published_elsewhere(successor_env, world):
    services = world["services"]
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    with TestClient(create_app(services)) as client:
        issuer = client.get("/api/v1/issuer").json()
        assert issuer["checkpoint"]["origin"] == ORIGIN
        assert issuer["checkpoint"]["url"] == "https://logs.example.com/log/v2/checkpoint"
        assert issuer["checkpoint"]["tiles"]["prefix"] == "https://logs.example.com/log/v2/"
        # The checkpoint is served under the origin's path, which the public nginx of logs.example.com proxies.
        served = client.get("/log/v2/checkpoint")
        assert served.status_code == 200 and served.text.startswith(ORIGIN + "\n1\n")
        assert client.get("/log/checkpoint").status_code == 404
        # No witness here: its name and key stay with the original instance.
        assert issuer["witness"] is None
        assert client.post("/witness/v1/add-checkpoint", content=b"old 1\n").status_code == 404
    assert not services.settings.witness_key_path.exists()


def test_the_original_instance_describes_itself_as_before(world):
    with TestClient(create_app(world["services"])) as client:
        issuer = client.get("/api/v1/issuer").json()
        base = world["services"].settings.public_base
        assert issuer["checkpoint"]["url"] == f"{base}/checkpoint"
        assert issuer["checkpoint"]["tiles"]["prefix"] == f"{base}/log/"
        assert issuer["witness"] is not None


def test_a_server_points_to_its_earlier_history_once_the_predecessor_leaf_is_in(successor_env, world):
    world["mcp"].tools["/a"] = [tool("forecast", "Weather for a city.", city="string")]
    world["targets"].append(make_target("io.example/weather", "/a"))
    services = world["services"]
    services.crawler.run()
    tid = next(t["id"] for t in services.store.all_targets() if t["name"] == "io.example/weather")
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{tid}").json()["predecessor"] is None
        record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
        earlier = client.get(f"/api/v1/servers/{tid}").json()["predecessor"]
        assert earlier == {"origin": OLD, "record": f"{PUBLIC}/log/api/v1/servers/{tid}"}
        at = client.get(f"/api/v1/servers/{tid}", params={"at": "2026-12-01T00:00:00Z"}).json()
        assert at["predecessor"]["record"] == f"{PUBLIC}/log/api/v1/servers/{tid}?at=2026-12-01T00%3A00%3A00Z"


def test_no_predecessor_base_no_pointer(world):
    world["mcp"].tools["/a"] = [tool("forecast", "Weather for a city.", city="string")]
    world["targets"].append(make_target("io.example/weather", "/a"))
    services = world["services"]
    services.crawler.run()
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    tid = next(t["id"] for t in services.store.all_targets() if t["name"] == "io.example/weather")
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{tid}").json()["predecessor"] is None


# -- the predecessor's record of each server, imported from its final snapshot (HISTOR 0.14.21) -----------------

import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402

from histor import lineage_view  # noqa: E402
from histor.lineage import LineageError, import_predecessor_servers  # noqa: E402
from histor.logbook import sign_document  # noqa: E402
from tests.test_lineage import OLD_KEY  # noqa: E402

EARLY = "2026-08-10T16:20:03Z"  # before the test clock (2026-09-01)
STEADY = "2026-08-16T07:19:56Z"


def _snapshot(tmp_path, rows, *, successor=ORIGIN, key=OLD_KEY, tamper=False):
    d = tmp_path / "final"
    d.mkdir()
    with gzip.open(d / "servers.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    digest = hashlib.sha256((d / "servers.jsonl.gz").read_bytes()).hexdigest()
    body = {"type": "histor.dataset/v1", "log": key.did, "createdAt": "2026-12-20T19:47:20Z",
            "treeHead": {"treeSize": 4458016}, "files": {"servers.jsonl.gz": {"sha256": digest, "rows": len(rows)}}}
    if successor:
        body["lineage"] = {"successor": {"origin": successor, "leafIndex": 4458015, "id": "urn:uuid:x"}}
    (d / "manifest.json").write_text(json.dumps(sign_document(key, body)))
    if tamper:
        with gzip.open(d / "servers.jsonl.gz", "at", encoding="utf-8") as f:
            f.write(json.dumps({"id": "ffffffffffffffff", "firstPinned": EARLY}) + "\n")
    return d


def _weather(world):
    world["mcp"].tools["/a"] = [tool("forecast", "Weather for a city.", city="string")]
    world["targets"].append(make_target("io.example/weather", "/a"))
    services = world["services"]
    services.crawler.run()
    t = next(t for t in services.store.all_targets() if t["name"] == "io.example/weather")
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    return services, t


def test_a_server_history_reads_across_the_switch_once_the_final_snapshot_is_imported(successor_env, world, tmp_path):
    services, t = _weather(world)
    with TestClient(create_app(services)) as client:
        before = client.get(f"/api/v1/servers/{t['id']}").json()
        assert before["server"]["firstPinned"] == t["first_pinned"] and "thisLog" not in before["server"]
        assert "earlier log" not in client.get(f"/s/{t['id']}").text  # nothing imported: the card is this log's alone
        snap = _snapshot(tmp_path, [
            {"id": t["id"], "firstPinned": EARLY, "unchangedSince": STEADY, "toolSetDigest": t["current_toolset"],
             "toolCount": 1, "changes": 17, "lastObserved": "2026-12-20T15:00:00Z"},
            {"id": "0000000000000001", "firstPinned": None},
        ])
        out = import_predecessor_servers(services, snap, OLD_KEY.did)
        assert out["rows"] == 1 and out["treeSize"] == 4458016
        page = client.get(f"/api/v1/servers/{t['id']}").json()
        s = page["server"]
        # Same set on both sides, no change since: the history goes back to the predecessor's first pin.
        assert s["firstPinned"] == EARLY and s["unchangedSince"] == STEADY and s["changes"] == 17
        assert s["thisLog"] == {"firstPinned": t["first_pinned"], "unchangedSince": t["unchanged_since"], "changes": 0}
        assert page["predecessor"]["firstPinned"] == EARLY and page["predecessor"]["changes"] == 17
        assert page["predecessor"]["record"] == f"{PUBLIC}/log/api/v1/servers/{t['id']}"
        listed = client.get("/api/v1/servers", params={"q": "weather"}).json()["servers"][0]
        assert listed["firstPinned"] == EARLY and listed["thisLog"]["firstPinned"] == t["first_pinned"]
        # The card a crawler, a link preview or an assistant reads without scripts tells the same history.
        card = client.get(f"/s/{t['id']}").text
        assert "17 changes on record since 2026-08-10; unchanged since 2026-08-16." in card
        assert card.count("17 changes on record since 2026-08-10") == 2  # description and og:description
        assert '<dd class="v">2026-08-10</dd>' in card and '<dd class="v">17</dd>' in card
        assert ("Includes HISTOR’s earlier log, which read this server from 2026-08-10 to 2026-12-20 and recorded "
                f'17 changes: <a href="{PUBLIC}/log/api/v1/servers/{t["id"]}">{OLD}</a>') in card
        assert "Учтён прежний журнал HISTOR" in client.get(f"/s/{t['id']}", params={"lang": "ru"}).text
        checked = client.post("/api/v1/check", json={"endpoint": t["endpoint"],
                                                      "tools": world["mcp"].tools["/a"]}).json()
        assert checked["observed"]["firstPinned"] == EARLY and checked["observed"]["unchangedSince"] == STEADY
        # Once only.
        with pytest.raises(LineageError):
            import_predecessor_servers(services, snap, OLD_KEY.did)


def test_the_import_refuses_a_snapshot_it_cannot_trust(successor_env, world, tmp_path):
    services, t = _weather(world)
    row = [{"id": t["id"], "firstPinned": EARLY}]
    for i, (kwargs, did) in enumerate([
        ({"tamper": True}, OLD_KEY.did),                       # file differs from the signed digest
        ({"successor": None}, OLD_KEY.did),                    # not a final snapshot
        ({"successor": "elsewhere.example/log"}, OLD_KEY.did),  # final, but of another lineage
        ({}, "did:key:z6MkhaXgBZDvotDkL5257faiztiGiC2QtKLGpbnnEGta2doK"),  # another key
    ]):
        sub = tmp_path / str(i)
        sub.mkdir()
        with pytest.raises(LineageError):
            import_predecessor_servers(services, _snapshot(sub, row, **kwargs), did)
    assert not services.store.has_predecessor_servers()


def test_the_view_counts_a_set_that_moved_across_the_switch():
    own = {"id": "a", "first_pinned": "2026-12-20T17:00:00Z", "unchanged_since": "2026-12-20T17:00:00Z",
           "changes": 0, "current_toolset": "sha256-new"}
    p = {"first_pinned": EARLY, "unchanged_since": STEADY, "toolset": "sha256-old", "changes": 3}
    m = lineage_view.merged(own, p)
    assert m["first_pinned"] == EARLY and m["unchanged_since"] == own["unchanged_since"] and m["changes"] == 4
    # Not read by this log yet: what HISTOR last knew.
    m = lineage_view.merged({"id": "a", "first_pinned": None, "unchanged_since": None, "changes": 0,
                             "current_toolset": None}, p)
    assert m["first_pinned"] == EARLY and m["unchanged_since"] == STEADY and m["changes"] == 3
    assert lineage_view.merged(own, None) is own


# -- the predecessor's timeline and changes inside the record (HISTOR 0.14.22) -------------------------------------

from histor.delivery_links import DeliveryLinks  # noqa: E402
from histor.predecessor_reader import PredecessorReader  # noqa: E402

OLD_ROW = {"from": "2026-08-10T16:20:03Z", "until": "2026-08-20T00:00:00Z", "count": 40, "status": "ok",
           "toolSetDigest": "sha256-old"}
OLD_CHANGE = {"id": 4242, "observed_at": "2026-08-15T00:00:00Z", "from_toolset": "sha256-a", "to_toolset": "sha256-old"}


class _Reader:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def record(self, target_id, at=None):
        self.calls.append((target_id, at))
        return self.answer(at) if callable(self.answer) else self.answer


def _imported(services, t, tmp_path):
    snap = _snapshot(tmp_path, [{"id": t["id"], "firstPinned": EARLY, "unchangedSince": STEADY,
                                 "toolSetDigest": "sha256-old", "changes": 1}])
    import_predecessor_servers(services, snap, OLD_KEY.did)


def test_the_record_holds_the_predecessors_rows_marked_with_their_log(successor_env, world, tmp_path):
    services, t = _weather(world)
    _imported(services, t, tmp_path)
    services.predecessor_reader = _Reader({"timeline": [OLD_ROW], "changes": [OLD_CHANGE]})
    with TestClient(create_app(services)) as client:
        page = client.get(f"/api/v1/servers/{t['id']}").json()
        assert page["predecessor"]["included"] is True
        logs = [r.get("log") for r in page["timeline"]]
        assert logs[0] is None and logs[-1] == OLD and logs.count(OLD) == 1, "this log's rows first, as before"
        assert page["timeline"][-1]["toolSetDigest"] == "sha256-old"
        assert page["changes"][-1] == {**OLD_CHANGE, "log": OLD}
        # Asked once: the predecessor is frozen.
        client.get(f"/api/v1/servers/{t['id']}")
        assert len(services.predecessor_reader.calls) == 2  # the reader caches; this fake counts every ask


def test_the_predecessors_rows_carry_delivery_links_for_paired_tools_only(successor_env, world, tmp_path):
    """The frozen log looks nothing up, so its rows are linked here; another seller's endpoint never is."""
    services, t = _weather(world)
    _imported(services, t, tmp_path)
    ours, theirs = "https://modelmarket.dev/tools/mcp/security", "https://seller.example/mcp"
    summary = {"added": [], "removed": [], "modified": [{"tool": "histor_check"}]}
    old = [{**OLD_CHANGE, "endpoint": ours, "summary": summary},
           {**OLD_CHANGE, "id": 4241, "endpoint": ours, "summary": {**summary, "modified": [{"tool": "other"}]}},
           {**OLD_CHANGE, "id": 4240, "endpoint": theirs, "summary": summary}]
    link = {"tool": "histor_check", "provider": "vet402", "method": "POST",
            "url": "https://modelmarket.dev/x402/histor-check", "recordUrl": "https://vet402.com/observatory/e/x"}
    services.predecessor_reader = _Reader({"timeline": [OLD_ROW], "changes": old})
    services.delivery_links = DeliveryLinks()
    services.delivery_links.worker = lambda _stop: None
    services.delivery_links._links = {ours: {"histor_check": [link]}}
    with TestClient(create_app(services)) as client:
        changes = client.get(f"/api/v1/servers/{t['id']}").json()["changes"][-3:]
    assert changes[0] == {**old[0], "log": OLD, "deliveryLinks": [link]}
    assert changes[1:] == [{**row, "log": OLD} for row in old[1:]], "no link, and otherwise untouched"


def test_an_unreadable_predecessor_leaves_the_record_as_before(successor_env, world, tmp_path):
    services, t = _weather(world)
    _imported(services, t, tmp_path)
    services.predecessor_reader = _Reader(None)
    with TestClient(create_app(services)) as client:
        r = client.get(f"/api/v1/servers/{t['id']}")
        assert r.status_code == 200
        page = r.json()
        assert page["predecessor"]["included"] is False
        assert all("log" not in row for row in page["timeline"]), "this log's rows as before"


def test_a_server_the_predecessor_never_pinned_is_not_asked_about(successor_env, world, tmp_path):
    services, t = _weather(world)
    snap = _snapshot(tmp_path, [{"id": "0000000000000001", "firstPinned": EARLY}])
    import_predecessor_servers(services, snap, OLD_KEY.did)
    services.predecessor_reader = _Reader({"timeline": [OLD_ROW]})
    with TestClient(create_app(services)) as client:
        page = client.get(f"/api/v1/servers/{t['id']}").json()
        assert services.predecessor_reader.calls == [] and "included" not in page["predecessor"]


def test_a_moment_before_the_switch_is_answered_with_the_predecessors_timeline(successor_env, world, tmp_path):
    services, t = _weather(world)
    _imported(services, t, tmp_path)
    services.predecessor_reader = _Reader(lambda at: {"timelineAt": at, "timeline": [OLD_ROW],
                                                      "labelsAt": {"observation": [{"id": "old-label"}]}})
    with TestClient(create_app(services)) as client:
        ans = client.get(f"/api/v1/servers/{t['id']}", params={"at": "2026-08-15T00:00:00Z"}).json()
        assert services.predecessor_reader.calls == [(t["id"], "2026-08-15T00:00:00Z")]
        assert ans["timeline"][-1].get("log") == OLD and ans["predecessor"]["included"] is True
        assert ans["labelsAt"]["observation"] == [{"id": "old-label"}]


def test_the_reader_keeps_answers_and_retries_failures_later():
    now = [0.0]
    calls = []

    def fetch(url):
        calls.append(url)
        if "bad" in url:
            raise OSError("down")
        return None if "gone" in url else {"timeline": []}

    r = PredecessorReader("https://h.example/log/", fetch, clock=lambda: now[0], keep=2)
    assert r.record("aa") == {"timeline": []} and r.record("aa") == {"timeline": []} and len(calls) == 1
    assert calls[0] == "https://h.example/log/api/v1/servers/aa"
    assert r.record("gone") is None and r.record("gone") is None and len(calls) == 2  # a 404 is an answer too
    assert r.record("bad") is None and r.record("bad") is None and len(calls) == 3  # not retried at once
    now[0] += 301
    assert r.record("bad") is None and len(calls) == 4
    assert r.record("aa", "2026-08-15T00:00:00Z") == {"timeline": []}
    assert calls[-1].endswith("/aa?at=2026-08-15T00%3A00%3A00Z")
    assert PredecessorReader("", fetch).record("aa") is None


def test_the_reader_is_bounded_by_size_not_only_by_number():
    # 4,096 records of up to 1.2 MB kept as objects took log v2 to its memory limit in a day (2026-12-23).
    import os

    calls = []

    def fetch(url):
        calls.append(url)
        return {"timeline": [os.urandom(4000).hex()]}   # about 4 kB compressed

    r = PredecessorReader("https://h.example/log", fetch, keep_bytes=20_000)
    first = r.record("s0")
    assert r.record("s0") == first and len(calls) == 1
    for i in range(1, 12):
        r.record(f"s{i}")
    assert r._bytes <= 20_000 and r._bytes == sum(len(v) for v in r._cache.values()) and 1 < len(r._cache) < 12
    assert r.record("s11") and len(calls) == 12, "the newest are kept"
    r.record("s0")
    assert len(calls) == 13, "the oldest were dropped"


# -- weekly numbers and counts across the switch (HISTOR 0.14.23) ------------------------------------------------

import copy  # noqa: E402

from histor import pages as pages_mod  # noqa: E402
from histor.lineage import import_predecessor_weeks  # noqa: E402
from histor.lineage import main as lineage_main  # noqa: E402

FROZEN = "2026-12-02T10:00:00Z"   # Wednesday of 2026-W49


def _numbers(start, until, **counts):
    return {"from": start, "until": until, "changes": 0, "serversChanged": 0, "changesWithoutVersionChange": 0,
            "serversChangedWithoutVersionChange": 0, "firstListed": 0, "firstRead": 0, "extrasChanges": 0,
            "serversWithExtrasChanges": 0, "mostChanged": [], **counts}


def _weeks_doc(both, listed_before):
    other = "0000000000000002"
    return {
        "type": "histor.predecessor-weeks/v1", "origin": OLD, "successor": ORIGIN, "lastRecordAt": FROZEN,
        "weeks": [
            _numbers("2026-11-23T00:00:00Z", "2026-11-30T00:00:00Z", changes=48743, serversChanged=7486, firstRead=5103),
            _numbers("2026-11-30T00:00:00Z", "2026-12-07T00:00:00Z", changes=7, serversChanged=2,
                     changesWithoutVersionChange=4, serversChangedWithoutVersionChange=1, firstListed=9, firstRead=5,
                     extrasChanges=3, serversWithExtrasChanges=1,
                     mostChanged=[{"id": other, "changes": 4, "name": "io.gone/one", "title": None}]),
        ],
        "last": {"changed": {both: [3, 0], other: [4, 4]}, "extras": {other: 3}},
        "changesByHour": {"2026-12-01T09": 5, "2026-12-02T09": 2}, "listedBefore": listed_before}


@pytest.fixture
def switched(successor_env, world, tmp_path):
    """A successor whose first crawl is two hours after the predecessor stopped: `known` was pinned there, `relisted`
    only listed there, `fresh` is in neither. `known` changes here too, once."""
    world["clock"].advance(days=92, hours=12)   # 2026-12-02 12:00
    tools = [tool("forecast", "Weather for a city.", city="string")]
    for name in ("known", "relisted", "fresh"):
        world["mcp"].tools[f"/{name}"] = tools
        world["targets"].append(make_target(f"io.example/{name}", f"/{name}"))
    services = world["services"]
    services.crawler.run()
    world["clock"].advance(hours=2)
    world["mcp"].tools["/known"] = [*tools, tool("alerts", "Alerts for a city.", city="string")]
    services.crawler.run()
    ids = {t["name"].split("/")[1]: t["id"] for t in services.store.all_targets()}
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    import_predecessor_servers(services, _snapshot(tmp_path, [
        {"id": ids["known"], "firstPinned": EARLY, "unchangedSince": "2026-12-01T09:00:00Z",
         "toolSetDigest": "sha256-old", "changes": 3}]), OLD_KEY.did)
    return services, ids, _weeks_doc(ids["known"], [ids["relisted"]])


def test_weeks_before_the_switch_are_the_predecessors_and_the_switch_week_is_both(switched):
    services, ids, doc = switched
    first = services.store.target(ids["known"])["first_listed"]
    assert first > FROZEN, first
    with TestClient(create_app(services)) as client:
        assert client.get("/api/v1/weekly/2026-W48").json()["changes"] == 0   # what readers saw from 20 to 23 December
    out = import_predecessor_weeks(services, doc)
    assert out["weeks"] == 2 and out["changedInLastWeek"] == 2
    # A number kept by 0.14.22 for the same week is not served again.
    services.store.set_meta_value("weekly.numbers/1:2026-W48", json.dumps(_numbers("x", "y")))
    assert services.store.get_meta("weekly.numbers/2:2026-W48") is None, "a week counted before the import is dropped"
    with TestClient(create_app(services)) as client:
        before = client.get("/api/v1/weekly/2026-W48").json()
        assert (before["changes"], before["serversChanged"], before["firstRead"]) == (48743, 7486, 5103)
        assert before["logs"] == [OLD]
        switch = client.get("/api/v1/weekly/2026-W49").json()
        # 7 there and 1 here; the server that changed in both is one server, and it moved no version here.
        assert (switch["changes"], switch["serversChanged"]) == (8, 2)
        assert (switch["changesWithoutVersionChange"], switch["serversChangedWithoutVersionChange"]) == (5, 2)
        # New: 9 there, and here only `fresh` was unknown; `relisted` was listed there but never read.
        assert (switch["firstListed"], switch["firstRead"]) == (10, 7)
        assert (switch["extrasChanges"], switch["serversWithExtrasChanges"]) == (3, 1)
        assert [(m["name"], m["changes"]) for m in switch["mostChanged"]] in (
            [("io.gone/one", 4), ("io.example/known", 4)], [("io.example/known", 4), ("io.gone/one", 4)])
        assert switch["logs"] == [OLD, ORIGIN]
        after = client.get("/api/v1/weekly/2026-W50").json()
        assert after["changes"] == 0 and "logs" not in after
        page = client.get("/weekly/2026-W49").text
        assert "both logs together" in page and "2 servers changed" in page
        assert "first log" in client.get("/weekly/2026-W48").text


def test_the_rolling_counts_include_the_predecessors_records(switched):
    services, _ids, doc = switched
    assert services.store.count_changes_since("2026-12-01T00:00:00Z") == 1
    import_predecessor_weeks(services, doc)
    assert services.store.count_changes_since("2026-12-01T00:00:00Z") == 8
    assert services.store.count_changes_since("2026-12-02T00:00:00Z") == 3
    assert services.store.count_changes_since("2026-12-02T10:00:00Z") == 1


def test_a_wrong_weeks_document_is_refused_and_an_import_happens_once(switched, tmp_path, capsys):
    services, ids, doc = switched

    def broken(change):
        d = copy.deepcopy(doc)
        change(d)
        return d
    for change, why in (
        (lambda d: d.update(origin="other.example/log"), "predecessor is"),
        (lambda d: d.update(successor="other.example/log/v2"), "not this log"),
        (lambda d: d.update(type="x"), "not a histor.predecessor-weeks/v1"),
        (lambda d: d["last"]["changed"].pop(ids["known"]), "do not add up"),
        (lambda d: d["weeks"][0].update(until="2026-11-29T00:00:00Z"), "a week is missing"),
        (lambda d: d.update(lastRecordAt="2026-12-09T00:00:00Z"), "last record"),
        (lambda d: d.pop("changesByHour"), "malformed"),
    ):
        with pytest.raises(LineageError, match=why):
            import_predecessor_weeks(services, broken(change))
    f = tmp_path / "weeks.json"
    f.write_text(json.dumps(doc))
    assert lineage_main(services, ["import-predecessor-weeks", "--file", str(f), "--dry-run"]) == 0
    assert services.store.get_meta("predecessor_weeks") is None
    assert lineage_main(services, ["import-predecessor-weeks", "--file", str(f)]) == 0
    assert lineage_main(services, ["import-predecessor-weeks", "--file", str(f)]) == 1
    assert "already imported" in capsys.readouterr().err


def test_a_server_that_changed_only_in_the_predecessor_counts_as_changed(switched):
    services, ids, _doc = switched
    rows = {r["name"]: r for r in services.store.survey_rows("2026-12-01T00:00:00Z", "2026-11-01T00:00:00Z",
                                                             "2026-12-01T00:00:00Z")}
    known, fresh = rows["io.example/known"], rows["io.example/fresh"]
    assert (known["steady"], known["recent"], known["ever"]) == (1, 1, 1), "first read in the predecessor, long ago"
    assert (fresh["steady"], fresh["recent"], fresh["ever"]) == (0, 0, 0)
    # Its own record here says nothing changed: the predecessor's still counts, by the day it changed.
    with services.store.db.transaction() as tx:
        tx.execute("UPDATE targets SET changes = 0 WHERE id = ?", (ids["known"],))
        tx.execute("UPDATE predecessor_servers SET toolset = (SELECT current_toolset FROM targets WHERE id = ?)", (ids["known"],))
    later = {r["name"]: r for r in services.store.survey_rows("2026-12-01T10:00:00Z", "2026-11-01T00:00:00Z",
                                                              "2026-12-01T00:00:00Z")}["io.example/known"]
    assert (later["recent"], later["ever"]) == (0, 1)
    assert pages_mod.survey(list(rows.values()), "2026-12-02T12:00:00Z")["remote"]["readForAMonth"]["changedInLast30Days"] == 1


def test_a_set_that_differs_across_the_switch_ages_out_of_the_last_30_days(switched):
    """It is a change dated by when this log first read the server. Undated, it stayed
    "changed in the last 30 days" for ever: a fixed floor of that figure from thirty days
    after the switch."""
    services, ids, _doc = switched
    with services.store.db.transaction() as tx:
        tx.execute("UPDATE targets SET changes = 0, first_pinned = ? WHERE id = ?", ("2026-12-21T06:00:00Z", ids["known"]))
        tx.execute("UPDATE predecessor_servers SET toolset = 'sha256-what-the-first-log-held', changes = 0 "
                   "WHERE target_id = ?", (ids["known"],))

    def known(changed_since):
        rows = services.store.survey_rows(changed_since, "2026-11-01T00:00:00Z", "2026-12-01T00:00:00Z")
        return next(r for r in rows if r["name"] == "io.example/known")

    soon = known("2026-12-01T00:00:00Z")            # counted on 31 December: the switch is inside the window
    assert (soon["recent"], soon["ever"]) == (1, 1)
    later = known("2027-01-30T00:00:00Z")           # counted on 1 March: it is not
    assert (later["recent"], later["ever"]) == (0, 1)


# -- a server only the predecessor log knew keeps its record and its page (HISTOR 0.14.36) -------------------------
# A successor lists what the registry lists from the switch on. A server that left the registry earlier is in no table
# of this log, and until 0.14.36 its page and record answered 404: the public example every guide links was one.

GONE = "0123456789abcdef"
GONE_CHANGE = {"id": 4242, "target_id": GONE, "label_id": "old-change-label", "observed_at": "2026-08-15T00:00:00Z",
               "from_toolset": "sha256-a", "to_toolset": "sha256-old",
               "summary": {"added": ["apply"], "removed": [], "modified": ["search", "status"]}}
GONE_RECORD = {
    "server": {"id": GONE, "name": "com.example/jobs", "title": "Jobs <b>desk</b>", "endpoint": "https://mcp.example.com/mcp",
               "transport": "streamable-http", "version": "1.4.0", "delisted": True, "lastStatus": "blocked-address",
               "lastObserved": "2026-11-05T11:23:38Z", "firstPinned": EARLY, "unchangedSince": STEADY,
               "observations": 61, "changes": 20, "toolCount": 2, "toolSetDigest": "sha256-old", "state": "unchanged",
               "badgeText": "unchanged 55d · 11-05"},
    "description": "Job applications for agents.",
    "labels": [{"id": "old-label", "methodShort": "observation", "verdict": "pass", "observed_at": EARLY, "leaf_index": 7}],
    "timeline": [OLD_ROW],
    "changes": [GONE_CHANGE],
    "predecessor": None,
    "tools": [{"name": "apply", "description": "Apply to a job."}, {"name": "search", "description": "Find jobs."}],
}


def _gone(world, tmp_path, answer=GONE_RECORD):
    """A successor whose predecessor pinned GONE; this log never listed it."""
    services, _ = _weather(world)
    snap = _snapshot(tmp_path, [{"id": GONE, "firstPinned": EARLY, "unchangedSince": STEADY,
                                 "toolSetDigest": "sha256-old", "toolCount": 2, "changes": 20,
                                 "lastObserved": "2026-11-05T11:23:38Z"}])
    import_predecessor_servers(services, snap, OLD_KEY.did)
    services.predecessor_reader = _Reader(answer)
    assert services.store.target(GONE) is None
    return services


def test_a_server_only_the_predecessor_knew_is_served_from_its_record(successor_env, world, tmp_path):
    services = _gone(world, tmp_path)
    with TestClient(create_app(services)) as client:
        r = client.get(f"/api/v1/servers/{GONE}")
        assert r.status_code == 200
        page = r.json()
        # The record is the predecessor's and says so: on the record, on the server and on every row.
        assert page["log"] == OLD and page["server"]["thisLog"] is None
        # "unchanged 55d" counts up to the day the closed log was asked: not a fact of its record.
        assert page["server"]["badgeText"] is None and page["server"]["state"] == "unchanged"
        assert page["server"]["name"] == "com.example/jobs" and page["server"]["changes"] == 20
        assert page["predecessor"] == {
            "origin": OLD, "record": f"{PUBLIC}/log/api/v1/servers/{GONE}", "included": True,
            "firstPinned": EARLY, "unchangedSince": STEADY, "toolSetDigest": "sha256-old", "toolCount": 2,
            "changes": 20, "lastObserved": "2026-11-05T11:23:38Z"}
        assert page["timeline"] == [{**OLD_ROW, "log": OLD}]
        assert page["changes"] == [{**GONE_CHANGE, "log": OLD}]
        assert page["labels"] == [{**GONE_RECORD["labels"][0], "log": OLD}]
        assert page["tools"] == GONE_RECORD["tools"] and "selectedChange" not in page
        assert services.predecessor_reader.calls == [(GONE, None)]


def test_its_page_opens_and_links_only_to_the_log_that_holds_it(successor_env, world, tmp_path):
    services = _gone(world, tmp_path)
    with TestClient(create_app(services)) as client:
        r = client.get(f"/s/{GONE}")
        assert r.status_code == 200
        html = r.text
        assert "<title>Jobs &lt;b&gt;desk&lt;/b&gt; MCP tools and history · HISTOR</title>" in html
        assert f'<link rel="canonical" href="{PUBLIC}/s/{GONE}"/>' in html
        assert 'class="warn-t earlier-only"' in html and "current log does not list this server" in html
        assert f'<a href="{PUBLIC}/log/api/v1/servers/{GONE}">{OLD}</a>' in html
        # The publisher's text is escaped, the facts and the tools are the predecessor's.
        assert "Jobs &lt;b&gt;desk&lt;/b&gt;" in html and "<b>desk</b>" not in html
        assert "2 tools as last observed on 2026-11-05. 20 changes on record since 2026-08-10" in html
        assert "Tools in this change: 1 added, 0 removed, 2 modified." in html
        assert "<code>apply</code> — Apply to a job." in html
        # This log holds no feed, check, diff or proof for the server: no link pretends it does.
        view, closed, _ = html.split('<div id="view" aria-live="polite">', 1)[1].partition("</ul></div></div>")
        assert closed and "prerender-tools" in view, "the slice is the record, not the rest of the landing"
        for dead in (f"/feed.xml?watch={GONE}", "/check?sample=", "/api/v1/changes/", "/api/v1/labels/",
                     "approval_relaxing"):
            assert dead not in view, dead
        ru = client.get(f"/s/{GONE}", params={"lang": "ru"})
        assert ru.status_code == 200 and "В действующем журнале HISTOR этого сервера нет" in ru.text
        # The approval filter has nothing to show for it here: the same record, not an error.
        assert client.get(f"/s/{GONE}", params={"approval_relaxing": "true"}).status_code == 200


def test_one_of_its_changes_can_be_named_and_another_is_unknown(successor_env, world, tmp_path):
    services = _gone(world, tmp_path)
    with TestClient(create_app(services)) as client:
        page = client.get(f"/api/v1/servers/{GONE}", params={"event": 4242}).json()
        assert page["selectedChange"] == {**GONE_CHANGE, "log": OLD}
        assert "Recorded tool change" in client.get(f"/s/{GONE}", params={"event": 4242}).text
        assert client.get(f"/api/v1/servers/{GONE}", params={"event": 7}).status_code == 404
        assert client.get(f"/s/{GONE}", params={"event": 7}).status_code == 404


def test_a_past_moment_of_such_a_server_is_the_predecessors_answer(successor_env, world, tmp_path):
    services = _gone(world, tmp_path, lambda at: {"server": GONE_RECORD["server"], "timelineAt": at,
                                                  "timeline": [OLD_ROW], "labelsAt": {"observation": [{"id": "old-label"}]}})
    with TestClient(create_app(services)) as client:
        ans = client.get(f"/api/v1/servers/{GONE}", params={"at": "2026-08-15T02:00:00+02:00"}).json()
        assert services.predecessor_reader.calls == [(GONE, "2026-08-15T00:00:00Z")]
        assert ans["log"] == OLD and ans["timelineAt"] == "2026-08-15T00:00:00Z"
        assert ans["timeline"] == [{**OLD_ROW, "log": OLD}]
        assert ans["labelsAt"] == {"observation": [{"id": "old-label", "log": OLD}]}
        assert ans["predecessor"]["record"].endswith(f"/log/api/v1/servers/{GONE}?at=2026-08-15T02%3A00%3A00%2B02%3A00")


def test_a_server_neither_log_knows_is_404_and_nobody_is_asked(successor_env, world, tmp_path):
    services = _gone(world, tmp_path)
    with TestClient(create_app(services)) as client:
        for unknown in ("fedcba9876543210", "not-an-id"):
            assert client.get(f"/api/v1/servers/{unknown}").status_code == 404
            assert client.get(f"/s/{unknown}").status_code == 404
        assert client.get("/api/v1/servers/fedcba9876543210", params={"at": "2026-08-15T00:00:00Z"}).status_code == 404
        # The confirmation-hint view is this log's own: nothing to show for a server it never listed.
        assert client.get(f"/api/v1/servers/{GONE}", params={"approval_relaxing": "true"}).status_code == 404
    assert services.predecessor_reader.calls == []


def test_an_unreadable_predecessor_is_a_retry_not_a_missing_server(successor_env, world, tmp_path):
    services = _gone(world, tmp_path, None)
    with TestClient(create_app(services)) as client:
        r = client.get(f"/api/v1/servers/{GONE}")
        assert r.status_code == 503 and r.headers["retry-after"] == "300"
        assert "cannot be read just now" in r.json()["detail"]
        page = client.get(f"/s/{GONE}")
        assert page.status_code == 503 and page.headers["retry-after"] == "300"


def test_without_a_predecessor_an_unknown_server_is_404_as_before(world, tmp_path):
    services = world["services"]
    services.predecessor_reader = _Reader(GONE_RECORD)
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{GONE}").status_code == 404
        assert client.get(f"/s/{GONE}").status_code == 404
    assert services.predecessor_reader.calls == []


def test_a_malformed_record_of_the_predecessor_never_breaks_the_page(successor_env, world, tmp_path):
    odd = {"server": {"id": GONE, "name": 7, "title": None, "endpoint": ["x"], "toolCount": "many", "changes": True},
           "description": {"a": 1}, "changes": "none", "tools": {"name": "x"}, "timeline": None}
    services = _gone(world, tmp_path, odd)
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{GONE}").status_code == 200
        r = client.get(f"/s/{GONE}")
        assert r.status_code == 200 and 'class="warn-t earlier-only"' in r.text
