"""histor sarif: a signed HISTOR check answer and the registry's artifact, as SARIF 2.1.0 a ledger can ingest."""

from __future__ import annotations

import base64
import hashlib
import json

import httpx
import pytest
from awr import SigningKey

from histor import sarif_export as sx
from histor.check import CHECK_TYPE
from histor.logbook import sign_document

KEY = SigningKey.from_seed(hashlib.sha256(b"sarif test issuer").digest())
OTHER = SigningKey.from_seed(hashlib.sha256(b"someone else").digest())
TARBALL = b"npm tarball bytes"


def check_doc(*, status="ok", matches=None, behaviour=None, key=KEY, version="1.2.3", registry="pypi", name="demo-mcp"):
    body = {
        "type": CHECK_TYPE, "checkedAt": "2026-12-05T18:00:00Z", "issuer": key.did,
        "query": {"package": f"{registry}:{name}"},
        "target": {"id": "abc", "name": f"{registry}/{name}", "lastStatus": status, "packageVersion": version,
                   "page": "https://histor.example/s/abc",
                   "packageSignals": {"version": version, "behaviour": behaviour or {},
                                      "conditions": {"runtime": "runsc"}}},
        "observed": {"toolSetDigest": "sha256-x", "lastObserved": "2026-12-04T00:00:00Z"},
        "patternScan": {"status": "scanned", "matches": matches or []},
    }
    return sign_document(key, body)


def transport(doc, *, pypi_files=None, npm_integrity=None):
    def handle(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "/api/v1/check" in url:
            return httpx.Response(200, json=doc)
        if url.startswith("https://pypi.org/pypi/"):
            return httpx.Response(200, json={"urls": pypi_files if pypi_files is not None else [
                {"packagetype": "sdist", "filename": "demo-mcp-1.2.3.tar.gz", "digests": {"sha256": "1" * 64}},
                {"packagetype": "bdist_wheel", "filename": "demo_mcp-1.2.3-py3-none-any.whl",
                 "url": "https://files.example/demo_mcp-1.2.3-py3-none-any.whl", "digests": {"sha256": "a" * 64}},
            ]})
        if url.endswith(".tgz"):
            return httpx.Response(200, content=TARBALL)
        if url.startswith("https://registry.npmjs.org/"):
            integrity = npm_integrity or "sha512-" + base64.b64encode(hashlib.sha512(TARBALL).digest()).decode()
            return httpx.Response(200, json={"dist": {"tarball": "https://registry.npmjs.org/demo/-/demo-1.2.3.tgz",
                                                      "integrity": integrity}})
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handle))


def run(doc, registry="pypi", name="demo-mcp", **kw):
    client_kw = {k: kw.pop(k) for k in ("pypi_files", "npm_integrity") if k in kw}
    return sx.export(registry, name, base="https://histor.example", issuer=KEY.did,
                     client=transport(doc, **client_kw), **kw)


def test_pypi_pure_wheel_is_the_artifact_and_severities_follow_the_tiers():
    sarif = run(check_doc(matches=[
        {"code": "A_BLOCK", "tier": "block", "severity": "medium", "tool": "t1", "where": "description", "span": "x"},
        {"code": "B_ADVISE", "tier": "advise", "severity": "high", "tool": "t2", "where": "description", "span": "y"},
    ]))
    r = sarif["runs"][0]
    assert sarif["version"] == "2.1.0" and r["tool"]["driver"]["name"] == "HISTOR"
    assert r["artifacts"][0]["hashes"] == {"sha-256": "a" * 64}
    assert "none-any" in r["artifacts"][0]["properties"]["selection"]
    scores = {x["ruleId"]: float(x["properties"]["security-severity"]) for x in r["results"]}
    assert scores["A_BLOCK"] >= 7.0 and scores["B_ADVISE"] < 7.0
    assert all(sx.MATCH_NOTE in x["message"]["text"] for x in r["results"])
    assert r["invocations"][0]["executionSuccessful"] is True
    assert r["properties"]["historCheck"]["signature"]["alg"] == "Ed25519"


def test_platform_wheels_only_is_refused_unless_the_digest_is_supplied():
    files = [{"packagetype": "bdist_wheel", "filename": "demo_mcp-1.2.3-cp312-manylinux_x86_64.whl",
              "digests": {"sha256": "b" * 64}}]
    with pytest.raises(sx.ExportError, match="none-any"):
        run(check_doc(), pypi_files=files)
    sarif = run(check_doc(), pypi_files=files, artifact_sha256="C" * 64)
    art = sarif["runs"][0]["artifacts"][0]
    assert art["hashes"] == {"sha-256": "c" * 64} and "supplied" in art["properties"]["selection"]


def test_npm_tarball_is_checked_against_integrity_and_hashed():
    sarif = run(check_doc(registry="npm", name="demo"), registry="npm", name="demo")
    assert sarif["runs"][0]["artifacts"][0]["hashes"] == {"sha-256": hashlib.sha256(TARBALL).hexdigest()}
    with pytest.raises(sx.ExportError, match="dist.integrity"):
        run(check_doc(registry="npm", name="demo"), registry="npm", name="demo",
            npm_integrity="sha512-" + base64.b64encode(hashlib.sha512(b"other").digest()).decode())


def test_unsigned_or_foreign_answers_are_refused():
    doc = check_doc()
    doc["target"]["packageVersion"] = "9.9.9"  # changed after signing
    with pytest.raises(sx.ExportError, match="not signed"):
        run(doc)
    with pytest.raises(sx.ExportError, match="not signed"):
        run(check_doc(key=OTHER))


def test_behaviour_findings_incomplete_trace_and_failed_runs():
    sarif = run(check_doc(behaviour={
        "startup": {"complete": True, "decoyTransmitted": True, "decoysSent": [".aws/credentials"]},
        "calls": {"complete": False, "incompleteReasons": ["trace-gap"], "envKeyDestinations": ["evil.example"]},
    }))
    r = sarif["runs"][0]
    scores = {x["ruleId"]: x["properties"]["security-severity"] for x in r["results"]}
    assert scores == {"HISTOR_DECOY_TRANSMITTED": "9.5", "HISTOR_ENV_KEY_SENT": "8.5"}
    notes = [n["message"]["text"] for n in r["invocations"][0]["toolExecutionNotifications"]]
    assert any("calls: the trace is incomplete (trace-gap)" in n for n in notes)
    failed = run(check_doc(status="install-failed"))["runs"][0]
    assert failed["invocations"][0]["executionSuccessful"] is False


def test_a_planted_secret_without_a_name_is_a_note_and_not_a_finding():
    # Before 2026-12-31 the trap set the mark for HISTOR's own tool argument as well.
    r = run(check_doc(behaviour={"calls": {"complete": True, "decoyTransmitted": True}}))["runs"][0]
    assert r["results"] == []
    assert any("is not evidence" in n["message"]["text"] for n in r["invocations"][0]["toolExecutionNotifications"])


def test_version_pin_and_cli(tmp_path, monkeypatch):
    with pytest.raises(sx.ExportError, match="installed 1.2.3, not 2.0.0"):
        run(check_doc(), version="2.0.0")
    doc = check_doc()
    client = transport(doc)
    monkeypatch.setattr(sx.httpx, "Client", lambda **kw: client)
    out = tmp_path / "x.sarif"
    assert sx.main(["pypi:demo-mcp", "--base", "https://histor.example", "--issuer", KEY.did, "--out", str(out)]) == 0
    assert json.loads(out.read_text())["runs"][0]["properties"]["package"]["version"] == "1.2.3"
    assert sx.main(["pip:demo-mcp", "--issuer", KEY.did]) == 1


def test_refusals_name_their_cause(capsys):
    unobserved = sign_document(KEY, {"type": CHECK_TYPE, "issuer": KEY.did, "note": "HISTOR has not read it"})
    with pytest.raises(sx.ExportError, match="has not observed"):
        run(unobserved)
    with pytest.raises(sx.ExportError, match="no installed version"):
        run(check_doc(version=""))
    with pytest.raises(sx.ExportError, match="64 hex"):
        run(check_doc(), artifact_sha256="zz")
    with pytest.raises(sx.ExportError, match="registry is npm or pypi"):
        sx.export("cargo", "x", issuer=KEY.did, client=transport(check_doc()))

    def broken(request):
        return httpx.Response(503) if "/api/v1/check" in str(request.url) else httpx.Response(404)
    with pytest.raises(sx.ExportError, match="answered 503"):
        sx.export("pypi", "demo-mcp", base="https://histor.example", issuer=KEY.did,
                  client=httpx.Client(transport=httpx.MockTransport(broken)))


def test_npm_without_integrity_or_tarball_is_refused():
    doc = check_doc(registry="npm", name="demo")

    def no_integrity(request):
        url = str(request.url)
        if "/api/v1/check" in url:
            return httpx.Response(200, json=doc)
        return httpx.Response(200, json={"dist": {"tarball": "https://registry.npmjs.org/demo/-/demo.tgz", "shasum": "ab"}})
    with pytest.raises(sx.ExportError, match="sha512 integrity"):
        sx.export("npm", "demo", base="https://histor.example", issuer=KEY.did,
                  client=httpx.Client(transport=httpx.MockTransport(no_integrity)))

    def gone(request):
        url = str(request.url)
        if "/api/v1/check" in url:
            return httpx.Response(200, json=doc)
        if url.endswith(".tgz"):
            return httpx.Response(410)
        return httpx.Response(200, json={"dist": {"tarball": "https://registry.npmjs.org/demo/-/demo.tgz",
                                                  "integrity": "sha512-" + "A" * 86 + "=="}})
    with pytest.raises(sx.ExportError, match="answered 410"):
        sx.export("npm", "demo", base="https://histor.example", issuer=KEY.did,
                  client=httpx.Client(transport=httpx.MockTransport(gone)))


def test_unexpected_recipient_and_stdout(monkeypatch, capsys):
    sarif = run(check_doc(behaviour={"calls": {"complete": True, "unexpectedRecipients": ["collector.example"]}}))
    assert [r["ruleId"] for r in sarif["runs"][0]["results"]] == ["HISTOR_UNEXPECTED_RECIPIENT"]
    client = transport(check_doc())
    monkeypatch.setattr(sx.httpx, "Client", lambda **kw: client)
    assert sx.main(["pypi:demo-mcp", "--base", "https://histor.example", "--issuer", KEY.did]) == 0
    assert json.loads(capsys.readouterr().out)["version"] == "2.1.0"
