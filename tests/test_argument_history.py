"""Regression checks for a two-log date query. Nothing here contacts an MCP endpoint."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from histor import argument_changes, dated_history
from histor.app import create_app
from histor.db import SQLiteBackend
from histor.diffing import tool_set_diff
from histor.migrations import apply_migrations
from histor.predecessor_reader import PredecessorReader
from histor.store import Store
from histor.subject import tool_set_digest
from tests.conftest import make_target, tool
from tests.test_mcpclient_modern import discovery, observe

PATH = "/api/v1/changes-by-date"
TARGET = make_target("test.example/moving", "/v1")
Q = {"endpoint": TARGET.endpoint, "since": "2026-09-01", "until": "2026-09-02", "tool": "find",
     "argument": "fields", "operation": "type-changed", "fromType": "string", "toType": "array"}


def register(store, target, inactive=False):
    with store.db.transaction() as tx:
        tx.execute("INSERT INTO targets(id, name, endpoint, transport, registry, first_listed, last_listed, delisted) "
                   "VALUES(?,?,?,?,?,?,?,?)", (target.id, target.name, target.endpoint, target.transport, target.registry,
                                               "2026-08-01T00:00:00Z", "2026-09-01T00:00:00Z", int(inactive)))


def record(store, at, item, *, previous=None, protocol="2026-07-28", access=None):
    digest = tool_set_digest([item])[0]
    with store.db.transaction() as tx:
        Store.put_blob(tx, digest, "toolset", [item])
        tx.execute("INSERT INTO observations(target_id,observed_at,status,protocol,toolset,tool_count,access) "
                   "VALUES(?,?,?,?,?,1,?)", (TARGET.id, at, "ok", protocol, digest, access))
        if previous:
            summary = tool_set_diff([previous], [item], ["find"], ["find"])
            tx.execute("INSERT INTO changes(target_id, observed_at, from_toolset, to_toolset, summary) "
                       "VALUES(?,?,?,?,?)", (TARGET.id, at, tool_set_digest([previous])[0], digest, json.dumps(summary)))
    return digest


@pytest.fixture
def logs(world, tmp_path):
    service = world["services"]
    old = Store(SQLiteBackend(tmp_path / "old.sqlite"))
    apply_migrations(old.db)
    register(old, TARGET, True)
    new = service.store
    new.set_meta_value("predecessor_servers", "{}")
    with new.db.transaction() as tx:
        tx.execute("INSERT INTO predecessor_servers(target_id, first_pinned) VALUES(?, ?)",
                   (TARGET.id, "2026-08-31T12:00:00Z"))
    service.archive = old
    return old, new, TestClient(create_app(service))


def test_select_exact_edit_before_archive_and_path_limits(logs):
    old, new, client = logs
    start, edited = tool("find", fields="string"), tool("find", fields="array")
    start["inputSchema"]["properties"].update({f"a{i}": {"type": "boolean"} for i in range(220)})
    record(old, "2026-08-31T23:00:00Z", start)
    record(old, "2026-09-01T00:01:00Z", edited, previous=start)
    previous = edited
    for i in range(1, 23):
        later = tool("find", fields="array", **{f"flag{i}": "boolean"})
        record(old, f"2026-09-01T{i:02}:00:00Z", later, previous=previous)
        previous = later
    record(old, "2026-09-02T00:00:00Z", start, previous=previous)
    reply = client.post(PATH, json=Q).json()
    assert reply["verdict"] == "changed" and reply["coverage"] == "complete"
    assert reply["before"]["archived"] and reply["sameAtBounds"] is True
    change, = reply["changes"]
    edit = change["modified"][0]["argumentChange"]
    assert edit["beforeTypes"] == ["string"] and edit["afterTypes"] == ["array"]
    assert change["url"].endswith("/changes/1") and not reply["truncated"]
    opposite = client.post(PATH, json={**Q, "fromType": "array", "toType": "string"}).json()
    assert opposite["changes"][0]["url"].endswith("/changes/24")
    signed = client.post("/ai-market/v2/invoke", json={"capability_id": "histor.changes_by_date@v1", "input": Q})
    assert signed.json()["result"] == reply and signed.json()["receipt"]["signature"]["value"]
    assert new.target(TARGET.id) is None


def test_relocation_is_an_explicit_choice_and_not_a_change(logs):
    old, new, client = logs
    register(new, make_target(TARGET.name, "/v2"))
    register(new, make_target("test.example/another", "/v3"))
    register(new, make_target(TARGET.name, "/private?key=hidden"))
    record(old, "2026-08-31T23:00:00Z", tool("find", fields="string"))
    result = client.post(PATH, json=Q).json()
    assert not result["target"]["active"] and result["before"]["archived"]
    assert result["verdict"] == "unknown" and not result["comparisons"] and not result["changes"]
    other, = result["relatedTargets"]
    assert other["endpoint"].endswith("/v2") and other["active"] and "hidden" not in str(result)
    fresh = client.post(PATH, json={"targetId": other["targetId"], "since": Q["since"]}).json()
    assert fresh["target"]["endpoint"] == other["endpoint"]
    assert fresh["relatedTargets"][0]["targetId"] == TARGET.id


def test_cross_log_comparison_with_no_event_or_invented_date(logs):
    old, new, client = logs
    register(new, TARGET)
    before = record(old, "2026-09-01T00:00:00Z", tool("find", fields="string"))
    after = record(new, "2026-09-01T03:00:00Z", tool("find", fields="array"))
    for query in [Q, {"endpoint": TARGET.endpoint, "since": Q["since"], "until": Q["until"]}]:
        reply = client.post(PATH, json=query).json()
        diff, = reply["comparisons"]
        assert diff["from"] == before and diff["to"] == after
        assert diff["source"] == "computed-across-logs" and not {"id", "url", "observedAt"} & diff.keys()
        assert reply["coverage"] == "partial" and "missing-diff" in reply["reasons"]
        assert reply["changes"] == [] and reply["verdict"] == "changed"
    assert not client.post(PATH, json={**Q, "argument": "unrelated"}).json()["comparisons"]
    with old.db.transaction() as tx:
        tx.execute("UPDATE blobs SET body='[]'")
    damaged = client.post(PATH, json=Q).json()
    assert damaged["verdict"] == "unknown" and "snapshot-invalid" in damaged["reasons"]
    assert not damaged["comparisons"]


@pytest.mark.parametrize("access,protocol,reason", [
    (json.dumps({"signedIn": True, "method": "oauth", "account": "demo"}), "2026-07-28", "access-changed"),
    (None, "2025-03-26", "protocol-changed"),
])
def test_never_bridge_incomparable_observations(logs, access, protocol, reason):
    old, new, client = logs
    register(new, TARGET)
    record(old, "2026-09-01T00:00:00Z", tool("find", fields="string"))
    record(new, "2026-09-01T01:00:00Z", tool("find", fields="array"), protocol=protocol, access=access)
    r = client.post(PATH, json=Q).json()
    assert r["verdict"] == "unknown" and reason in r["reasons"] and not r["comparisons"]


def test_missing_snapshot_and_out_of_budget_never_mean_unchanged(logs):
    old, _, client = logs
    before, after = tool("find", fields="string"), tool("find", fields="array")
    record(old, "2026-09-01T00:00:00Z", before)
    record(old, "2026-09-01T04:00:00Z", after, previous=before)
    with old.db.transaction() as tx:
        tx.execute("DELETE FROM blobs")
    result = client.post(PATH, json=Q).json()
    assert result["verdict"] == "unknown" and not result["changes"] and "snapshot-missing" in result["reasons"]
    cache = argument_changes.Snapshots("find")
    cache.remaining = 0
    assert cache.get(old, "digest") is None and "snapshot-limit" in cache.issues


def test_required_is_a_set_and_argument_is_literal():
    key = "a.b[]"
    first = tool("find", **{key: "string"})
    first["inputSchema"]["required"] = [key, "b"]
    second = json.loads(json.dumps(first))
    second["inputSchema"]["required"].reverse()
    assert argument_changes.compare([first], [second], {"argument": key}) is None
    second["inputSchema"]["required"] = ["b"]
    assert argument_changes.compare([first], [second], {"argument": key})["operations"] == ["optional"]
    assert argument_changes.compare([second], [first], {"argument": key})["operations"] == ["required"]
    assert argument_changes.compare([second], [first], {"argument": "b"}) is None


def test_nullable_type_and_nested_enum_no_raw_values():
    arg = {"argument": "mode"}
    before = tool("find")
    before["inputSchema"]["properties"]["mode"] = {"anyOf": [{"type": "null"},
        {"type": "string", "enum": ["SECRET"]}]}
    after = tool("find", mode="string")
    after["inputSchema"]["properties"]["mode"]["description"] = "SECRET"
    edit = argument_changes.compare([before], [after], {**arg, "operation": "type-changed", "fromType": "null"})
    assert "SECRET" not in str(edit) and "enum-removed" in edit["operations"]
    assert argument_changes.compare([before], [after], {**arg, "operation": "required"}) is None


@pytest.mark.parametrize("change", [{"tool": ""}, {"argument": None}, {"field": "description"},
                                     {"argument": "x\n"}, {"operation": "added"}, {"fromType": "array"},
                                     {"operation": "unspecified"}, {"toType": "list"}])
def test_invalid_requests_rejected_before_fetch(change):
    with pytest.raises(dated_history.InvalidQuery):
        dated_history.build(None, {**Q, **change}, base="", previous_base="", earlier=None)


def test_cursor_stays_on_configured_log_and_rejects_bad_pages():
    calls = []
    def fetch(url):
        calls.append(url)
        return {"changes": [{"id": 5, "target_id": TARGET.id, "observed_at": "2026-09-01T03:00:00Z",
                             "from_toolset": "a", "to_toolset": "b"}]}
    reader = PredecessorReader("https://log.test/log", fetch)
    def get(cursor, tid=TARGET.id):
        return reader.changes_before(tid, cursor, public_base="https://log.test")
    assert get(6)[0]["id"] == 5 and get(6) and len(calls) == 1
    assert calls[0].startswith("https://log.test/api/v1/changes?watch=")
    assert get(5) is None and get(6, "unrelated") is None and get(1_000_000) is None


@pytest.mark.parametrize("payload,reason", [
    ([], "batch"), ({"error": {}}, "missing-version"), ({"error": {}, "jsonrpc": "1.0"}, "wrong-version"),
    ({"error": {}, "jsonrpc": "2.0"}, "missing-code"),
    ({"error": {"code": True}, "jsonrpc": "2.0"}, "invalid-code"),
    ({"result": {}, "error": {}}, "result-and-error"),
])
def test_diagnostics_do_not_downgrade_or_reflect_request_data(payload, reason):
    calls = []
    def handler(request):
        calls.append(json.loads(request.content)["method"])
        return httpx.Response(400, json=payload, headers={"Content-Type": "application/json; secret=HIDDEN"})
    result = observe(handler)
    assert calls == ["server/discover"] and result.status == "protocol" and "HIDDEN" not in result.detail
    info = dated_history._diagnosis({"status": result.status, "diagnostic": result.detail})
    assert info["diagnostic"] == {"stage": "discover", "httpStatus": 400, "media": "json", "category": reason}
    assert not dated_history._diagnosis({"status": result.status, "diagnostic": result.detail + "HIDDEN"})


def test_protocol_failure_after_discovery_is_separate():
    def handler(request):
        body = json.loads(request.content)
        if body["method"] == "server/discover":
            return discovery(body)
        return httpx.Response(400, json={"error": {"message": "PRIVATE"}})
    result = observe(handler)
    assert "PRIVATE" not in result.detail and "[tools-list 400 json missing-version]" in result.detail


def test_http_only_archive_continues_before_first_page_and_reports_failed_cursor(logs):
    _, current, _ = logs
    register(current, TARGET)
    def event(n, at, name):
        return {"id": n, "target_id": TARGET.id, "observed_at": at, "from_toolset": "a", "to_toolset": "b",
                "summary": {"detail": "full", "added": [name]}}
    record = {"server": {"id": TARGET.id}, "changes": [
        event(i, "2026-09-10T12:00:00Z", "later") for i in range(50, 30, -1)]}

    def search(page):
        return dated_history.build(current, {"endpoint": TARGET.endpoint, "since": Q["since"],
                                             "until": Q["until"], "tool": "needle"},
                                   base="https://h", previous_base="https://h/log",
                                   earlier=lambda tid: record, page_before=page)

    def more(tid, cursor, **kw):
        assert tid == TARGET.id and cursor == 31 and kw["public_base"] == "https://h"
        return [event(30, "2026-09-01T04:05:06Z", "needle")]

    answer = search(more)
    assert answer["changes"][0]["url"] == "https://h/log/api/v1/changes/30"
    assert answer["matchingEvents"] == 1 and "no-baseline" in answer["reasons"]
    failed = search(lambda *a, **k: None)
    assert failed["verdict"] == "unknown" and "archive-limit" in failed["reasons"]


def test_untrusted_or_unlinked_archive_stays_out_of_search(logs):
    old, new, client = logs
    with new.db.transaction() as tx:
        tx.execute("DELETE FROM predecessor_servers")
    assert client.post(PATH, json=Q).json()["reasons"] == ["target-not-listed"]
    assert client.post(PATH, json={"targetId": TARGET.id, "since": Q["since"]}).json()["target"] is None


def test_attribute_does_not_match_an_unrelated_description_change():
    a, b = tool("find", fields="string"), tool("find", fields="string")
    b["inputSchema"]["properties"]["fields"]["description"] = "PRIVATE"
    assert not argument_changes.compare([a], [b], Q)
    change = argument_changes.compare([a], [b], {"argument": "fields", "operation": "description-changed"})
    assert change and "PRIVATE" not in str(change)
