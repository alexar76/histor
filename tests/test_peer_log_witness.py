"""scripts/ops/peer-log-witness: the audit of a peer's full log (Canari's format) and the hand-off to HISTOR's witness.

The witness here is HISTOR's own (``/witness/v1/add-checkpoint`` through the app), so the request body and the
consistency proofs the script computes are checked by the code that will receive them in production.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from histor import merkle
from histor.app import create_app
from histor.service import build


def _peer_log_witness_script() -> Path:
    here = Path(__file__).resolve()
    for root in (here.parents[2], here.parents[3], here.parents[1]):
        candidate = root / "scripts/ops/peer-log-witness/peer_log_witness.py"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("scripts/ops/peer-log-witness/peer_log_witness.py")


try:
    _SCRIPT = _peer_log_witness_script()
except FileNotFoundError:
    pytest.skip(
        "peer-log-witness lives in the monorepo scripts/ tree, not the histor satellite",
        allow_module_level=True,
    )

_spec = importlib.util.spec_from_file_location("peer_log_witness", _SCRIPT)
plw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plw)

ORIGIN = "example.test/peer/log"
LOG_ID = "peer-test-log"
KEY = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(b"peer log key").digest())
PUB = KEY.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
KEYID = hashlib.sha256(PUB).hexdigest()


def _vkey(name: str, type_byte: int, public: bytes) -> str:
    kid = hashlib.sha256(name.encode() + b"\n" + bytes([type_byte]) + public).digest()[:4]
    return f"{name}+{kid.hex()}+{base64.b64encode(bytes([type_byte]) + public).decode()}"


CFG = {"log_id": LOG_ID, "origin": ORIGIN, "vkey": _vkey(ORIGIN, 0x01, PUB), "keyid": KEYID,
       "base_url": "https://peer.example/log", "witness_url": "http://testserver/witness/v1"}


def _canon(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def make_log(n_entries: int, head_sizes: list[int], *, checkpoint_size: int | None = None, tag: str = "") -> dict[str, bytes]:
    entries = [_canon({"kind": "source-snapshot", "payload": {"n": i, **({"t": tag} if tag else {})}, "seq": i, "spec": "canari-log-entry/v1",
                       "timestamp": "2026-12-05T00:00:00Z"}) for i in range(n_entries)]
    tree = plw.Tree([plw.leaf_hash(e) for e in entries])
    heads, prev = [], None
    for size in head_sizes:
        body = {"log_id": LOG_ID, "root": tree.root(0, size).hex(), "size": size,
                "spec": "canari-append-only-log/v1", "timestamp": "2026-12-05T00:00:00Z"}
        if prev is not None:
            body["prev"] = hashlib.sha256(_canon(prev)).hexdigest()
        sig = KEY.sign(b"canari-tree-head/v1\x00" + _canon(body)).hex()
        heads.append(_canon({"body": body, "signature": {"keyid": KEYID, "scheme": "ed25519", "sig": sig}}))
        prev = body
    size = head_sizes[-1] if checkpoint_size is None else checkpoint_size
    text = f"{ORIGIN}\n{size}\n{base64.b64encode(tree.root(0, size)).decode()}\n"
    kid = bytes.fromhex(CFG["vkey"].split("+")[1])
    note = text + "\n" + f"— {ORIGIN} {base64.b64encode(kid + KEY.sign(text.encode())).decode()}\n"
    return {
        "log.jsonl": b"".join(e + b"\n" for e in entries),
        "heads.jsonl": b"".join(h + b"\n" for h in heads),
        "public_key.json": json.dumps({"key": {"keytype": "ed25519", "keyval": {"public": PUB.hex()},
                                               "scheme": "ed25519"}, "keyid": KEYID}).encode(),
        "checkpoint.txt": note.encode(),
        "witnesses.json": b"[]",
    }


def test_tree_matches_histor_merkle_and_proofs_verify():
    leaves = [merkle.leaf_hash(f"x{i}".encode()) for i in range(37)]
    tree = plw.Tree(leaves)
    for first in range(1, 38):
        for second in range(first, 38):
            proof = tree.consistency_proof(first, second)
            assert merkle.verify_consistency(first, second, proof, tree.root(0, first), tree.root(0, second))


def test_audit_passes_a_genuine_log_and_notes_the_unsigned_tail():
    out = plw.audit(CFG, make_log(12, [3, 7, 11]), {})
    assert [c["check"] for c in out["checks"]] == ["entries", "key", "heads", "prefix", "checkpoint"]
    assert out["checkpoint"]["size"] == 11 and out["entries"] == 12
    assert any("after the newest signed head" in n for n in out["notes"])


@pytest.mark.parametrize("tamper, message", [
    (lambda f: f.update({"log.jsonl": f["log.jsonl"].replace(b'"n":2', b'"n":9')}), "root differs"),
    (lambda f: f.update({"heads.jsonl": b"\n".join(f["heads.jsonl"].split(b"\n")[1:])}), "prev"),
    (lambda f: f.update({"log.jsonl": f["log.jsonl"].replace(b'"seq":4', b'"seq":5')}), "seq"),
    (lambda f: f.update({"public_key.json": f["public_key.json"].replace(KEYID.encode(), b"ab" * 32)}), "pinned"),
])
def test_audit_refuses_tampering(tamper, message):
    files = make_log(10, [4, 8])
    tamper(files)
    with pytest.raises(plw.AuditError, match=message):
        plw.audit(CFG, files, {})


def test_bad_head_signature_and_bad_checkpoint_are_refused():
    files = make_log(10, [4, 8])
    lines = files["heads.jsonl"].split(b"\n")
    head = json.loads(lines[1])
    head["signature"]["sig"] = KEY.sign(b"something else").hex()
    lines[1] = _canon(head)
    with pytest.raises(plw.AuditError, match="signature does not verify"):
        plw.audit(CFG, dict(files, **{"heads.jsonl": b"\n".join(lines)}), {})
    other = make_log(10, [4, 8], checkpoint_size=6)
    other["checkpoint.txt"] = other["checkpoint.txt"].replace(b"\n6\n", b"\n7\n")
    with pytest.raises(plw.AuditError, match="checkpoint"):
        plw.audit(CFG, other, {})


def test_history_rewrite_since_the_last_run_is_caught():
    yesterday = make_log(6, [3, 6])
    today = make_log(9, [3, 6, 9])
    plw.audit(CFG, today, {"log.jsonl": yesterday["log.jsonl"], "heads.jsonl": yesterday["heads.jsonl"]})
    forked = dict(yesterday)
    forked["log.jsonl"] = yesterday["log.jsonl"].replace(b'"n":1', b'"n":7')
    with pytest.raises(plw.AuditError, match="history rewritten"):
        plw.audit(CFG, today, {"log.jsonl": forked["log.jsonl"]})


@pytest.fixture
def histor_witness(settings, tmp_path):
    known = tmp_path / "known-logs.json"
    known.write_text(json.dumps([{"origin": ORIGIN, "vkey": CFG["vkey"]}]))
    s = replace(settings, witness_logs=str(known), log_origin="histor.test/log", witness_name="histor.test/witness")
    services = build(s)
    try:
        yield TestClient(create_app(services)), services
    finally:
        services.close()


def test_histor_witness_cosigns_what_the_script_submits(histor_witness, tmp_path, monkeypatch):
    client, services = histor_witness

    def post(url, note, tree, size, old, timeout=30):
        r = client.post("/witness/v1/add-checkpoint", content=plw.request_body(note, tree, size, old).encode())
        return r.status_code, r.text

    monkeypatch.setattr(plw, "submit", post)
    state = tmp_path / "state"
    state.mkdir()
    w_vkey = _vkey("histor.test/witness", 0x04, services.witness.key.public_key_bytes)
    for n, heads in ((5, [5]), (9, [5, 9]), (14, [5, 9, 14])):
        files = make_log(n, heads)
        out = plw.audit(CFG, files, {})
        result = plw.witness_round(CFG["witness_url"], out["_note"], out["_tree"], out["checkpoint"]["size"], state)
        assert result["status"] == 200, result
        text, _ = plw.parse_note(out["_note"])
        _, sigs = plw.parse_note(out["_note"].rstrip("\n") + "\n" + result["cosignature"] + "\n")
        assert plw.cosignature_time(text, sigs, w_vkey) is not None
    # the witness's size wins when the script's memory is behind (409 then one retry with a proof)
    (state / "witness-size").write_text("5\n")
    files = make_log(20, [5, 9, 14, 20])
    out = plw.audit(CFG, files, {})
    result = plw.witness_round(CFG["witness_url"], out["_note"], out["_tree"], 20, state)
    assert result["status"] == 200 and result["old"] == 14
    assert (state / "witness-size").read_text().strip() == "20"


# -- the run as the timer starts it: files, state, exit codes ---------------------------------------------------

def _cfg_file(tmp_path, **extra):
    p = tmp_path / "peer.json"
    p.write_text(json.dumps({**CFG, **extra}))
    return p


def _serve(monkeypatch, files):
    def fetch(url, timeout=30):
        name = url.rsplit("/", 1)[1]
        if name not in files:
            raise plw.urllib.error.URLError("no such file")
        return files[name]
    monkeypatch.setattr(plw, "fetch", fetch)


def test_main_writes_report_history_and_state_and_catches_a_rewrite_next_day(tmp_path, monkeypatch):
    cfg, state, out = _cfg_file(tmp_path, witness_url=""), tmp_path / "state", tmp_path / "out"
    _serve(monkeypatch, make_log(6, [3, 6]))
    assert plw.main(["--config", str(cfg), "--state", str(state), "--out", str(out)]) == 0
    report = json.loads((out / "report.json").read_text())
    assert report["ok"] is True and report["entries"] == 6 and (state / "log.jsonl").is_file()
    _serve(monkeypatch, make_log(9, [3, 6, 9]))
    assert plw.main(["--config", str(cfg), "--state", str(state), "--out", str(out)]) == 0
    assert "byte prefixes" in json.loads((out / "report.json").read_text())["checks"][3]["detail"]
    # The publisher re-signs a different history with the same key: every head verifies on its own.
    _serve(monkeypatch, make_log(10, [3, 6, 10], tag="fork"))
    assert plw.main(["--config", str(cfg), "--state", str(state), "--out", str(out)]) == 1
    failed = json.loads((out / "report.json").read_text())
    assert failed["ok"] is False and "history rewritten" in failed["failure"]
    lines = (out / "history.jsonl").read_text().splitlines()
    assert [json.loads(x)["ok"] for x in lines] == [True, True, False]


def test_main_fetch_failure_and_witness_refusal_exit_2(tmp_path, monkeypatch):
    cfg = _cfg_file(tmp_path)
    files = make_log(4, [4])
    del files["heads.jsonl"]
    _serve(monkeypatch, files)
    assert plw.main(["--config", str(cfg), "--state", str(tmp_path / "s"), "--out", str(tmp_path / "o")]) == 2
    assert "could not complete" in json.loads((tmp_path / "o" / "report.json").read_text())["failure"]
    _serve(monkeypatch, make_log(4, [4]))
    monkeypatch.setattr(plw, "submit", lambda *a, **k: (404, "unknown log origin\n"))
    assert plw.main(["--config", str(cfg), "--state", str(tmp_path / "s2"), "--out", str(tmp_path / "o2")]) == 2
    report = json.loads((tmp_path / "o2" / "report.json").read_text())
    assert report["ok"] is True and report["histor_witness"]["status"] == 404
    assert not (tmp_path / "o2" / "checkpoint-cosigned.txt").exists()
    assert plw.main(["--config", str(cfg), "--state", str(tmp_path / "s3"), "--out", str(tmp_path / "o3"), "--no-submit"]) == 0


def test_cosignatures_from_listed_witnesses_are_verified():
    files = make_log(5, [5])
    text, _ = plw.parse_note(files["checkpoint.txt"].decode())
    wkey = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(b"a witness").digest())
    wpub = wkey.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    wvkey = _vkey("witness.example", 0x04, wpub)
    ts = 1796477105
    sig = wkey.sign(f"cosignature/v1\ntime {ts}\n".encode() + text.encode())
    kid = bytes.fromhex(wvkey.split("+")[1])
    line = f"— witness.example {base64.b64encode(kid + ts.to_bytes(8, 'big') + sig).decode()}\n"
    files["checkpoint.txt"] = files["checkpoint.txt"] + line.encode()
    files["witnesses.json"] = json.dumps([{"name": "witness.example", "vkey": wvkey},
                                          {"name": "absent.example", "vkey": _vkey("absent.example", 0x04, PUB)},
                                          {"name": "broken", "vkey": "broken+00000000+AAAA"}]).encode()
    out = plw.audit(CFG, files, {})
    assert [w["cosigned"] for w in out["witnesses"]] == [True, False, False]
    assert out["witnesses"][0]["time"] == "2026-12-05T13:25:05Z"


@pytest.mark.parametrize("mutate, message", [
    (lambda f: f.update({"log.jsonl": f["log.jsonl"].rstrip(b"\n")}), "newline"),
    (lambda f: f.update({"log.jsonl": f["log.jsonl"].replace(b'"seq":1', b'"seq": 1', 1)}), "canonical"),
    (lambda f: f.update({"log.jsonl": b"not json\n" + f["log.jsonl"]}), "not JSON"),
    (lambda f: f.update({"checkpoint.txt": f["checkpoint.txt"].replace(b"\n\n", b"\n", 1)}), "signed note"),
    (lambda f: f.update({"checkpoint.txt": f["checkpoint.txt"].replace("— ".encode(), b"- ")}), "em dash"),
    (lambda f: f.update({"checkpoint.txt": f["checkpoint.txt"].replace(ORIGIN.encode(), b"other.example/log", 1)}), "origin"),
    (lambda f: f.update({"heads.jsonl": b""}), "no signed heads"),
    (lambda f: f.update({"public_key.json": json.dumps({"key": {"keytype": "rsa", "keyval": {"public": "00"}},
                                                         "keyid": KEYID}).encode()}), "one Ed25519 key"),
])
def test_malformed_files_are_failures_not_skips(mutate, message):
    files = make_log(6, [3, 6])
    mutate(files)
    with pytest.raises(plw.AuditError, match=message):
        plw.audit(CFG, files, {})


def test_head_sizes_must_not_shrink_or_outrun_the_log():
    files = make_log(6, [3, 6])
    lines = files["heads.jsonl"].split(b"\n")
    big = make_log(8, [3, 8])["heads.jsonl"].split(b"\n")[1]
    with pytest.raises(plw.AuditError, match="the log has 6 entries"):
        plw.audit(CFG, dict(files, **{"heads.jsonl": lines[0] + b"\n" + big + b"\n"}), {})
    with pytest.raises(plw.AuditError, match="below the previous"):
        plw.audit(CFG, make_log(6, [6, 3]), {})


def test_vkey_with_a_wrong_key_id_is_refused():
    with pytest.raises(plw.AuditError, match="key id"):
        plw.parse_vkey(CFG["vkey"].replace(CFG["vkey"].split("+")[1], "00000000"))


def test_real_http_fetch_and_submit_against_a_local_server(tmp_path):
    """fetch() and submit() over real sockets: files served, a witness answering 200 then an error status."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    files = make_log(5, [5])
    seen: list[str] = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            name = self.path.rsplit("/", 1)[1]
            body = files.get(name)
            self.send_response(200 if body is not None else 404)
            self.end_headers()
            self.wfile.write(body or b"")

        def do_POST(self):
            seen.append(self.rfile.read(int(self.headers["content-length"])).decode())
            status, reply = (200, "— w.example AAAA\n") if len(seen) == 1 else (422, "the consistency proof does not verify\n")
            data = reply.encode()
            self.send_response(status)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert plw.fetch(f"{base}/log/log.jsonl") == files["log.jsonl"]
        with pytest.raises(plw.urllib.error.HTTPError):
            plw.fetch(f"{base}/log/missing.json")
        out = plw.audit(CFG, files, {})
        assert plw.submit(f"{base}/witness/v1", out["_note"], out["_tree"], 5, 0) == (200, "— w.example AAAA\n")
        assert seen[0].startswith("old 0\n\n" + ORIGIN)
        status, body = plw.submit(f"{base}/witness/v1", out["_note"], out["_tree"], 5, 0)
        assert status == 422 and "does not verify" in body
    finally:
        server.shutdown()
