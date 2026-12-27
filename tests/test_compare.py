"""Public comparison of observed snapshots and the history between them."""

import pytest
from fastapi.testclient import TestClient

from histor import compare, upgrade_brief
from histor.app import create_app
from histor.instructions import stored
from histor.subject import tool_set_digest
from tests.conftest import make_target, tool

PATH = "/api/v1/compare"
SERVER = make_target("dev.formguide/formguide", "/formguide")


def frontier(description, outputs="string"):
    return {**tool("get_frontier"), "outputSchema": {
        "type": "object", "properties": {"frontier": {"description": description, "type": outputs}},
    }}


def record(world, tools, instructions=None):
    crawler = world["services"].crawler
    mcp = world["mcp"]
    mcp.server_versions["/formguide"] = "1.0.0"
    mcp.tools["/formguide"] = tools
    if instructions is None:
        mcp.instructions.pop("/formguide", None)
    else:
        mcp.instructions["/formguide"] = instructions
    world["clock"].advance(hours=1)
    crawler.run()
    return tool_set_digest(tools)[0], world["clock"]()


def request(before, after, **options):
    return {
        "endpoint": SERVER.endpoint, "previousToolSetDigest": before, "toolSetDigest": after,
        "workflows": [{"id": "workflow-1", "tools": ["get_frontier"]}], **options,
    }


@pytest.fixture
def api(world):
    world["targets"].append(SERVER)
    with TestClient(create_app(world["services"])) as client:
        yield client, world


def test_formguide_compares_contract_and_instructions_without_running_tools(api):
    client, world = api
    first, first_at = record(world, [frontier("Old field description")], "MCP server instructions before")
    second, second_at = record(world, [frontier("New field description")], "MCP server instructions after")
    call_count = len(world["mcp"].calls)
    response = client.post(PATH, json=request(first, second, beforeAt=first_at, afterAt=second_at))
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert len(world["mcp"].calls) == call_count
    assert "MCP server instructions before" not in response.text and "MCP server instructions after" not in response.text
    result = response.json()
    assert result["type"] == "histor.compare/v1" and result["status"] == "compared"
    assert result["before"]["serverVersion"] == result["after"]["serverVersion"] == "1.0.0"
    for role, digest, at in (("before", first, first_at), ("after", second, second_at)):
        side = result[role]
        assert side["toolSetDigest"] == digest and side["observedAt"] == at
        assert tool_set_digest(client.get(side["toolSetUrl"]).json())[0] == digest
        assert client.get(side["proofUrl"]).json()["sth"] == result["sth"]
    assert result["instructions"] == {"status": "changed", "beforeDigest": stored("MCP server instructions before")[0],
                                      "afterDigest": stored("MCP server instructions after")[0]}
    item, = result["history"]["instructionsChanges"]
    assert item["observedAt"] == second_at
    change, = result["history"]["changes"]
    assert change["affectedTools"] == ["get_frontier"]
    assert client.get(change["evidenceUrl"]).status_code == 200
    dependency, = result["report"]["dependencies"]
    selected, = dependency["selectedTools"]
    assert selected["outputSchemaPaths"] == ['$."properties"."frontier"."description"']
    assert dependency["workflows"][0]["status"] == "retest"


def test_compare_net_difference_and_intermediate_events_are_distinct(api, monkeypatch):
    client, world = api
    baseline_tools = [frontier("First"), tool("get_status")]
    first, first_at = record(world, baseline_tools)
    transient, _ = record(world, [frontier("Transient"), tool("get_status")], "Temporary instructions")
    third, _ = record(world, [*baseline_tools, tool("new_tool")])
    result = client.post(PATH, json=request(first, third)).json()
    assert result["status"] == "compared"
    events = result["history"]["changes"]
    assert [(event["beforeToolSetDigest"], event["afterToolSetDigest"]) for event in events] == [
        (first, transient), (transient, third),
    ]
    assert all(event["affectedTools"] == ["get_frontier"] for event in events)
    assert result["report"]["dependencies"][0]["workflows"][0]["status"] == "no_observed_change"
    assert result["instructions"] == {"status": "unchanged", "beforeDigest": "", "afterDigest": ""}
    assert len(result["history"]["instructionsChanges"]) == 2
    _, restored_at = record(world, baseline_tools)
    same = client.post(PATH, json=request(first, first, beforeAt=first_at, afterAt=restored_at)).json()
    assert same["status"] == "compared"
    assert len(same["history"]["changes"]) == 3
    assert same["history"]["changes"][-1]["affectedTools"] == []
    assert same["report"]["dependencies"][0]["workflows"][0]["status"] == "no_observed_change"
    assert client.post(PATH, json=request(first, first)).json()["reason"] == "before-time-required"

    monkeypatch.setattr(compare, "MAX_OBSERVATIONS", 1)
    monkeypatch.setattr(compare, "MAX_CHANGES", 1)
    limited = client.post(PATH, json=request(first, first, beforeAt=first_at, afterAt=restored_at)).json()
    assert limited["history"]["truncated"] and limited["history"]["instructionsCoverage"] == "partial"
    assert len(limited["history"]["changes"]) == limited["history"]["observationsExamined"] == 1


def test_compare_does_not_infer_instructions_through_failed_or_unknown_reads(api):
    client, world = api
    first, first_at = record(world, [frontier("First")])
    world["mcp"].status["/formguide"] = 503
    world["clock"].advance(hours=1)
    world["services"].crawler.run()
    del world["mcp"].status["/formguide"]
    after, after_at = record(world, [frontier("New")], "New instructions")
    options = request(first, after, beforeAt=first_at, afterAt=after_at)
    result = client.post(PATH, json=options).json()
    assert result["status"] == "compared" and result["instructions"]["status"] == "changed"
    assert result["history"]["failedObservations"] == 1
    assert result["history"]["instructionsCoverage"] == "partial" and not result["history"]["instructionsChanges"]

    with world["services"].store.db.transaction() as tx:
        tx.execute("UPDATE observations SET instructions=NULL WHERE observed_at=?", (first_at,))
    unknown = client.post(PATH, json=options).json()
    assert unknown["instructions"]["status"] == "unknown" and unknown["instructions"]["beforeDigest"] is None


def test_compare_returns_observed_history_when_tool_report_exceeds_snapshot_limit(api, monkeypatch):
    client, world = api
    before_tools = [frontier("Original")]
    first, first_at = record(world, before_tools)
    record(world, [frontier("Temporary")], "Temporary instructions")
    _, restored_at = record(world, before_tools)
    monkeypatch.setattr(upgrade_brief, "MAX_SNAPSHOT_BYTES", 1)

    result = client.post(PATH, json=request(first, first, beforeAt=first_at, afterAt=restored_at)).json()
    assert result["status"] == "partial" and result["reason"] == "snapshot-unavailable"
    assert result["report"] is None
    assert all(result[side]["proofUrl"] for side in ("before", "after"))
    assert len(result["history"]["changes"]) == len(result["history"]["instructionsChanges"]) == 2
    assert result["instructions"] == {"status": "unchanged", "beforeDigest": "", "afterDigest": ""}


def test_compare_keeps_unobserved_cutoffs_and_other_targets_unknown(api):
    client, world = api
    first, first_at = record(world, [frontier("First")])
    second, second_at = record(world, [frontier("Second")])
    assert client.post(PATH, json=request(first, second, beforeAt=second_at)).json()["reason"] == "before-not-observed"
    assert client.post(PATH, json=request(first, second, afterAt=first_at)).json()["reason"] == "after-not-observed"
    assert client.post(PATH, json=request(second, first)).json()["reason"] == "before-not-observed"
    other = make_target("example.dev/other", "/other")
    world["targets"].append(other)
    world["mcp"].tools["/other"] = [frontier("Second")]
    record(world, [frontier("Second")])
    payload = request(first, second, targetId=other.id)
    payload.pop("endpoint")
    result = client.post(PATH, json=payload).json()
    assert result["status"] == "unknown" and result["reason"] == "before-not-observed" and result["report"] is None


def test_compare_rejects_non_public_fields_and_supports_cross_origin_preflight(api):
    client, world = api
    digest, _ = record(world, [frontier("First")])
    args = request(digest, digest)
    preflight = client.options(PATH, headers={"origin": "https://example.test"})
    assert preflight.status_code == 204 and preflight.headers["access-control-allow-origin"] == "*"
    assert client.post(PATH, content="{}").status_code == 415
    assert client.post(PATH, json={**args, "beforeAt": "2026-09-01T00:00:00"}).status_code == 422
    assert client.post(PATH, json={**args, "tools": [{"name": "local"}]}).status_code == 422
    assert client.post(PATH, json={**args, "endpoint": "https://user:token@example.test/mcp"}).status_code == 422
    assert client.post(PATH, json={**args, "targetId": SERVER.id}).status_code == 422


def test_comparison_schema_diff_bounds_work_and_distinguishes_boolean_from_number(monkeypatch):
    diff = upgrade_brief._comparison_schema_diff
    assert diff({"const": True}, {"const": 1}) == [{"path": '$."const"'}]
    assert diff({"type": ["boolean"]}, {"type": ["number"]}) == [{"path": '$."type"[0]', "typeOwner": "$"}]
    key = "a" * 10_000
    assert diff({key: [1, 2]}, {key: [1, 3]}) == [{"path": "…"}]
    monkeypatch.setattr(upgrade_brief, "MAX_COMPARISON_SCHEMA_VISITS", 5)
    assert diff({"enum": list(range(20))}, {"enum": list(range(21))}) == [{"path": "…"}]
