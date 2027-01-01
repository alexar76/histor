"""UTC boundaries, reversions, archive provenance and missing evidence."""
import json

import pytest
from fastapi.testclient import TestClient

from histor import dated_history
from histor.app import create_app
from tests.conftest import make_target, tool

NAME = "io.example/date"
PATH = "/api/v1/changes-by-date"
QUERY = {"name": NAME, "since": "2026-09-01", "until": "2026-09-02"}


@pytest.fixture
def history(world):
    target = make_target(NAME, "/day")
    world["targets"].append(target)
    service, clock = world["services"], world["clock"]

    def read(tools, hours=12):
        clock.advance(hours=hours)
        world["mcp"].tools["/day"] = tools
        service.crawler.run()

    read([tool("original")], 0)
    read([tool("original", "changed"), tool("temporary")])
    read([tool("original")])
    read([tool("original")])
    # Just outside the window. Never include a future reading.
    read([tool("later")])
    with TestClient(create_app(service)) as client:
        yield client, service.store, target


def test_reversion_and_signed_invoke(history):
    client, _, target = history
    result = client.post(PATH, json=QUERY).json()
    assert result["verdict"] == "changed" and result["sameAtBounds"] is True
    assert [r["count"] for r in result["toolCounts"]] == [1, 2, 1]
    assert result["coverage"] == "complete" and result["reasons"] == []
    assert result["before"]["observedAt"] == "2026-09-01T00:00:00Z"
    assert result["after"]["observedAt"] == "2026-09-02T12:00:00Z"
    add, remove = result["changes"]
    assert add["added"] == remove["removed"] == ["temporary"]
    assert add["modified"][0]["tool"] == "original" and "description" in add["modified"][0]["fields"]
    assert add["url"].endswith("/api/v1/changes/1")
    for selector in ({"endpoint": target.endpoint}, {"targetId": target.id}):
        body = {"capability_id": "histor.changes_by_date@v1",
                "input": {**selector, "since": QUERY["since"], "until": QUERY["until"]}}
        signed = client.post("/ai-market/v2/invoke", json=body).json()
        assert signed["result"] == result
        assert signed["receipt"]["capability_id"] == body["capability_id"] and signed["receipt"]["signature"]["value"]


def test_same_day_and_coverage(history):
    client, store, _ = history
    stable = {**QUERY, "since": QUERY["until"]}
    assert client.post(PATH, json=stable).json()["verdict"] == "unchanged"
    assert client.post(PATH, json={**QUERY, "since": "2026-08-01", "until": "2026-08-02"}).json()["coverage"] == "none"
    stale = client.post(PATH, json={**QUERY, "since": "2026-09-03", "until": "2026-09-10"}).json()
    assert stale["verdict"] == "unknown" and "no-later-read" in stale["reasons"]
    with store.db.transaction() as tx:
        tx.execute("UPDATE observations SET status='robots-disallowed',toolset=NULL WHERE observed_at=?",
                   ("2026-09-02T12:00:00Z",))
    blocked = client.post(PATH, json=stable).json()
    assert blocked["verdict"] == "unknown" and blocked["gaps"][0]["status"] == "robots-disallowed"
    assert blocked["after"]["toolSetDigest"] is None
    partial = client.post(PATH, json=QUERY).json()
    assert partial["verdict"] == "changed" and partial["coverage"] == "partial"


def test_access_and_limits(history, monkeypatch):
    client, store, _ = history
    access = json.dumps({"signedIn": True, "method": "oauth", "account": "Demo", "private": "do-not-export"})
    with store.db.transaction() as tx:
        tx.execute("UPDATE observations SET access=? WHERE observed_at=?", (access, "2026-09-02T12:00:00Z"))
    reply = client.post(PATH, json=QUERY).json()
    assert reply["verdict"] == "unknown" and "access-changed" in reply["reasons"]
    assert reply["after"]["access"]["account"] == "Demo" and "do-not-export" not in str(reply)
    monkeypatch.setattr(dated_history, "EVENTS", 1)
    monkeypatch.setattr(dated_history, "READS", 1)
    reply = client.post(PATH, json=QUERY).json()
    assert reply["truncated"] and len(reply["changes"]) == 1
    assert {"read-limit", "event-limit"} <= set(reply["reasons"])
    assert reply["after"]["observedAt"] == "2026-09-02T12:00:00Z"


def test_no_guessing_or_arbitrary_fetch(history):
    client, _, _ = history
    for bad in ({"since": "2026-02-29"}, {"since": "20260901"}, {"since": "2026-09-03"},
                {"until": "2100-01-01"}, {"package": "npm:test"}, {"unexpected": True},
                {"name": ""}, {"since": 42}, {"since": None}):
        assert client.post(PATH, json={**QUERY, **bad}).status_code == 400
    for endpoint in ("https://user:pw@example.org/", "https://example.org/?token=a", "file:///etc"):
        assert client.post(PATH, json={"since": QUERY["since"], "endpoint": endpoint}).status_code == 400
    missing = client.post(PATH, json={"since": QUERY["since"], "package": "pypi:Unlisted_Test"}).json()
    assert missing["verdict"] == "unknown" and missing["reasons"] == ["target-not-listed"]


def test_different_protocol_in_the_middle_and_truncated_details(history):
    client, store, _ = history
    with store.db.transaction() as tx:
        tx.execute("UPDATE observations SET protocol='2026-07-28' WHERE observed_at=?",
                   ("2026-09-01T12:00:00Z",))
        tx.execute("UPDATE changes SET summary=? WHERE id=1", (json.dumps({"added": ["t"] * 21}),))
    result = client.post(PATH, json=QUERY).json()
    assert result["truncated"] and len(result["changes"][0]["added"]) == 20
    assert result["verdict"] == "unknown" and "protocol-changed" in result["reasons"]
    result = client.post(PATH, json={**QUERY, "until": "2026-09-03"}).json()
    assert result["verdict"] == "changed" and result["coverage"] == "partial"


def test_prior_log_is_linked_and_never_uses_a_later_date(history):
    _, store, target = history
    query = {**QUERY, "since": "2026-08-30", "until": "2026-08-31"}
    old = {"server": {"id": target.id}, "timeline": [
        {"from": "2026-08-31T12:00:00Z", "until": "2026-09-01T03:00:00Z", "status": "ok",
         "toolSetDigest": "b", "toolCount": 2},
        {"from": "2026-08-29T22:00:00Z", "until": "2026-08-30T12:00:00Z", "status": "ok",
         "toolSetDigest": "a", "toolCount": 1}],
        "changes": [{"id": 42, "target_id": target.id, "observed_at": "2026-08-31T12:00:00Z",
                     "from_toolset": "a", "to_toolset": "b", "summary": {"added": ["example"]}}]}
    result = dated_history.build(store, query, base="https://test", previous_base="https://test/log",
                                 earlier=lambda tid: old if tid == target.id else None)
    assert result["verdict"] == "changed" and result["coverage"] == "partial"
    assert result["changes"][0]["url"] == "https://test/log/api/v1/changes/42"
    assert result["after"]["observedAt"] == "2026-08-31T12:00:00Z"
    assert result["before"]["observedAt"] == "2026-08-29T22:00:00Z"
    assert [r["count"] for r in result["toolCounts"]] == [1, 2]


def test_tool_paths_before_limits_and_signed_receipt(history):
    client, store, _ = history
    patches = [{"path": '$."anyOf"[0]."required"[0]', "old": '"number"', "new": '"company_number"'},
               {"path": '$."properties"."company_number"."description"', "new": '"do-not-export"'},
               {"path": '$."properties"."number"."type"', "old": '"string"'}]
    moved = [{"tool": f"other{i}", "fields": {"description": [["+", "x" * 3900]]}} for i in range(22)]
    moved.append({"tool": "company_lookup", "fields": {"description": [], "inputSchema": patches}})
    with store.db.transaction() as tx:
        tx.execute("UPDATE changes SET summary=? WHERE id=1", (json.dumps({"modified": moved, "detail": "full"}),))
    assert client.post(PATH, json=QUERY).json()["changes"][0]["truncated"]
    query = {**QUERY, "tool": "company_lookup", "field": "inputSchema"}
    result = client.post(PATH, json=query).json()
    assert result["verdict"] == "changed" and not result["truncated"]
    assert result["filter"] == {"tool": "company_lookup", "field": "inputSchema"}
    event, = result["changes"]
    mod, = event["modified"]
    assert mod["fields"] == ["inputSchema"] and "do-not-export" not in str(result)
    assert mod["schemaChanges"]["inputSchema"] == [
        {"path": patches[0]["path"], "op": "changed", "old": "number", "new": "company_number"},
        {"path": patches[1]["path"], "op": "added"},
        {"path": patches[2]["path"], "op": "removed", "old": "string"}]
    body = {"capability_id": "histor.changes_by_date@v1", "input": query}
    signed = client.post("/ai-market/v2/invoke", json=body).json()
    assert signed["result"] == result and signed["receipt"]["signature"]["value"]
    assert client.post(PATH, json={**query, "field": "outputSchema"}).json()["verdict"] == "unchanged"


def test_tool_scope_and_missing_details(history):
    client, store, _ = history
    def search(**filters):
        return client.post(PATH, json={**QUERY, **filters}).json()

    result = search(tool="temporary")
    assert result["verdict"] == "changed"
    assert result["changes"][0]["added"] == result["changes"][1]["removed"] == ["temporary"]
    assert all(not e["modified"] for e in result["changes"])
    assert search(tool="Temporary")["verdict"] == "unchanged"
    assert search(tool="original", field="description")["verdict"] == "changed"
    assert search(tool="original", field="inputSchema")["changes"] == []
    with store.db.transaction() as tx:
        tx.execute("UPDATE changes SET summary=? WHERE id=1", (json.dumps({"detail": "names-only"}),))
    result = search(tool="original", field="inputSchema")
    assert result["verdict"] == "unknown" and "detail-limit" in result["reasons"]
    assert result["truncated"] and not result["changes"]
    with store.db.transaction() as tx:
        tx.execute("DELETE FROM changes WHERE id=1")
    result = search(tool="other")
    assert result["verdict"] == "unknown" and "missing-diff" in result["reasons"]


@pytest.mark.parametrize("extra", [{"field": "inputSchema"}, {"tool": None}, {"tool": "  "},
                                   {"tool": "a\nb"}, {"tool": "x" * 257}, {"tool": 1},
                                   {"tool": "ok", "field": "other"}, {"tool": "ok", "field": None}])
def test_bad_tool_filters(history, extra):
    assert history[0].post(PATH, json={**QUERY, **extra}).status_code == 400


def test_long_month_keeps_paths_for_both_schemas_at_the_end():
    changes = []
    for i in range(8):
        paths = [{"op": "changed", "path": f'$."properties"."value_{n}"'} for n in range(200)]
        changes.append({"truncated": False, "url": f"https://log/{i}", "modified": [
            {"tool": "escrito_procesal", "schemaChanges": {"inputSchema": paths, "outputSchema": paths}}]})
    dated_history._budget_paths(changes)
    assert len(json.dumps(changes)) <= 48_000
    for event in changes:
        assert event["truncated"]
        for paths in event["modified"][0]["schemaChanges"].values():
            assert 0 < len(paths) < 200
            assert paths[0]["path"] == '$."properties"."value_0"'
