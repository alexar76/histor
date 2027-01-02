"""Third-party assessments never fill a missing observation or alter a signed log."""
import hashlib
import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from histor import external_evidence as ext
from histor.app import create_app
from tests.conftest import make_target, tool


def index(tmp_path, monkeypatch, target, n=1):
    record = {"targetId": target.id, "endpointSha256": hashlib.sha256(target.endpoint.encode()).hexdigest(),
              "day": "2026-09-01", "tool": "check", "field": "inputSchema", "assessment": "breaking",
              "arguments": [{"argument": "limit", "operation": "type-changed",
                             "lostTypes": ["number", "null"], "toType": "integer"},
                            {"argument": "other", "operation": "removed"}]}
    path = tmp_path / "index.json"
    path.write_text(json.dumps({"sourceSha256": "a" * 64, "records": [
        {**record, "row": i+1} for i in range(n)]}))
    monkeypatch.setattr(ext, "INDEX_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    return str(path)


def test_unreviewed_input(tmp_path):
    p = tmp_path / "bad"
    p.write_text("{}")
    with pytest.raises(ValueError, match="unreviewed"):
        ext.ExternalEvidence(str(p))


def test_identity_and_limits(tmp_path, monkeypatch):
    t = make_target("test/one", "/one")
    evidence = ext.ExternalEvidence(index(tmp_path, monkeypatch, t, 40))
    h = {"target": {"id": t.id, "endpoint": t.endpoint},
         "window": {"since": "2026-09-01T00:00:00Z", "until": "2026-09-01T23:59:59Z"}}
    result = evidence.lookup(h)
    assert result["total"] == 40 and len(result["records"]) == 32 and result["truncated"]
    for target in [None, {"id": t.id, "endpoint": t.endpoint + "/"},
                   {"id": "other", "endpoint": t.endpoint}]:
        assert evidence.lookup({**h, "target": target}) is None
    for focus in [{"field": "outputSchema"}, {"tool": "Check"}, {"argument": "other", "operation": "type-changed"},
                  {"argument": "limit", "fromType": "string"}, {"argument": "limit", "toType": "number"}]:
        assert evidence.lookup({**h, "filter": focus}) is None
    assert evidence.lookup({**h, "window": {"since": "2026-09-02", "until": "2026-09-03"}}) is None


def test_http_and_signed_response_do_not_promote_external_claim(world, tmp_path, monkeypatch):
    t = make_target("test/one", "/one")
    world["targets"].append(t)
    world["mcp"].tools["/one"] = [tool("check")]
    service = world["services"]
    service.crawler.run()
    query = {"targetId": t.id, "since": "2026-09-01", "until": "2026-09-01", "tool": "check",
             "argument": "limit", "operation": "type-changed", "fromType": "null", "toType": "integer"}
    path = "/api/v1/changes-by-date"
    original = TestClient(create_app(service)).post(path, json=query).json()
    assert original["verdict"] == "unknown" and "externalEvidence" not in original
    service.settings = replace(service.settings, external_evidence_file=index(tmp_path, monkeypatch, t))
    with TestClient(create_app(service)) as client:
        enriched = client.post(path, json=query).json()
        signed = client.post("/ai-market/v2/invoke", json={"capability_id": "histor.changes_by_date@v1",
                                                          "input": query}).json()
        assert signed["result"] == enriched and signed["receipt"]["signature"]["value"]
        extra = enriched.pop("externalEvidence")
        assert original == enriched
        assert extra["kind"] == "third-party-report" and extra["total"] == 1
        assert [c["argument"] for c in extra["records"][0]["arguments"]] == ["limit"]
