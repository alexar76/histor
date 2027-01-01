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
