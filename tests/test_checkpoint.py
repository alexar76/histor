"""histor-tlog/2: C2SP checkpoints, signed notes, cosignatures and the witness."""
from __future__ import annotations

import base64
import hashlib
import json
import struct

import pytest
from awr import SigningKey
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi.testclient import TestClient

from histor import merkle
from histor.app import create_app
from histor.checkpoint import (
    COSIGNATURE_V1_TYPE,
    LOG_KEY_TYPE,
    MLDSA44_TYPE,
    MLDSAUnavailable,
    Note,
    NoteError,
    SignatureLine,
    VerifierKey,
    checkpoint_text,
    cosign,
    cosigned_subtree,
    key_id,
    mldsa44_available,
    mldsa44_cosignature_message,
    origin_hash,
    parse_checkpoint_text,
    parse_note,
    parse_signature_line,
    sign_checkpoint,
    verify_cosignature,
    verify_log_signature,
    vkey,
)
from histor.service import build
from histor.witness import SIZE_MEDIA, load_known_logs

ORIGIN = "example.com/log"
LOG_KEY = SigningKey.from_seed(hashlib.sha256(b"log").digest())
WIT_KEY = SigningKey.from_seed(hashlib.sha256(b"witness").digest())
ROOT = hashlib.sha256(b"root").digest()
PQ_NAME = "example.com/witness-pq"
needs_mldsa = pytest.mark.skipif(not mldsa44_available(), reason="dilithium-py not installed")


def _pq_keys(label: bytes = b"pq witness"):
    from dilithium_py.ml_dsa import ML_DSA_44
    return ML_DSA_44.key_derive(hashlib.sha256(label).digest())  # (public key, secret key)


def _pq_cosign(secret: bytes, public: bytes, name: str, text: str, timestamp: int) -> SignatureLine:
    from dilithium_py.ml_dsa import ML_DSA_44
    sig = ML_DSA_44.sign(secret, mldsa44_cosignature_message(text, name, timestamp), ctx=b"", deterministic=True)
    return SignatureLine(name, key_id(name, MLDSA44_TYPE, public), struct.pack(">Q", timestamp) + sig)


# -- format primitives, checked against an independent re-implementation of the spec ------

def _ref_key_id(name: str, t: int, pub: bytes) -> bytes:
    return hashlib.sha256(name.encode() + b"\n" + bytes([t]) + pub).digest()[:4]


def test_key_id_and_vkey_follow_signed_note():
    pub = LOG_KEY.public_key_bytes
    assert key_id(ORIGIN, LOG_KEY_TYPE, pub) == _ref_key_id(ORIGIN, 1, pub)
    v = vkey(ORIGIN, LOG_KEY_TYPE, pub)
    name, hex_id, b64key = v.split("+", 2)
    assert name == ORIGIN and hex_id == _ref_key_id(ORIGIN, 1, pub).hex()
    assert base64.b64decode(b64key) == b"\x01" + pub
    parsed = VerifierKey.parse(v)
    assert parsed.public_key == pub and parsed.type_byte == 1


def test_vkey_with_plus_in_the_base64_part_parses():
    # The base64 part is standard base64 and may hold '+': only the first two '+' separate. Two public
    # witness keys that cosign this log (mcp-tool-set-digest/vectors/vkey-cases.json has more cases).
    for text, want_id in (
        ("krabbel.ct.ipng.ch+4b10dbd8+BO4sLOtnhktlqMCejDx9C5LDd+/xZxbmBb6BP9ZD2Def", "4b10dbd8"),
        ("staging.witness.transparency.goog/ring-any-bells+2e1a8dc9+BG5JTpLc3FJtwzgh1Uv+Qelz9qeOH2bfWjS1s0s+y4rL",
         "2e1a8dc9"),
    ):
        assert len(text.split("+")) > 3
        key = VerifierKey.parse(text)
        assert key.key_id.hex() == want_id and key.type_byte == 4 and len(key.public_key) == 32
    with pytest.raises(NoteError):
        # A name with '+' cannot be told from the separators: read from the left, the second part is no key id.
        VerifierKey.parse("example.com/a+b+3fb1844f+AekyeRrm56hApGFkyQR4ZCbV54Id2LKaANYcrnKv3U2k")


def test_checkpoint_note_is_byte_exact_and_verifies_with_raw_ed25519():
    full = sign_checkpoint(LOG_KEY, ORIGIN, 8, ROOT)
    lines = full.split("\n")
    assert lines[0] == ORIGIN and lines[3] == "" and lines[-1] == "" and len(lines) == 6
    expected_text = f"{ORIGIN}\n8\n{base64.b64encode(ROOT).decode()}\n"
    assert full.startswith(expected_text + "\n— " + ORIGIN + " ")
    raw = base64.b64decode(full.split(" ")[-1])
    assert raw[:4] == _ref_key_id(ORIGIN, 1, LOG_KEY.public_key_bytes)
    Ed25519PublicKey.from_public_bytes(LOG_KEY.public_key_bytes).verify(raw[4:], expected_text.encode())
    note = parse_note(full)
    assert note.text == expected_text
    assert verify_log_signature(note, VerifierKey.parse(vkey(ORIGIN, LOG_KEY_TYPE, LOG_KEY.public_key_bytes)))
    # another key with the same name does not verify, and a wrong id is ignored, not accepted
    other = SigningKey.from_seed(hashlib.sha256(b"other").digest())
    assert not verify_log_signature(note, VerifierKey(ORIGIN, LOG_KEY_TYPE, other.public_key_bytes))


def test_cosignature_v1_is_byte_exact():
    text = checkpoint_text(ORIGIN, 8, ROOT)
    line = cosign(WIT_KEY, "example.com/witness", text, 1761800000)
    assert line.key_id == _ref_key_id("example.com/witness", 4, WIT_KEY.public_key_bytes)
    assert line.signature[:8] == struct.pack(">Q", 1761800000)
    msg = b"cosignature/v1\ntime 1761800000\n" + text.encode()
    Ed25519PublicKey.from_public_bytes(WIT_KEY.public_key_bytes).verify(line.signature[8:], msg)
    rendered = line.render()
    assert rendered.startswith("— example.com/witness ") and rendered.endswith("\n")
    v = VerifierKey.parse(vkey("example.com/witness", COSIGNATURE_V1_TYPE, WIT_KEY.public_key_bytes))
    assert verify_cosignature(text, parse_signature_line(rendered[:-1]), v) == 1761800000
    # the cosignature does not verify as a log signature, nor over a changed text
    assert not verify_log_signature(Note(text, (line,)), VerifierKey(ORIGIN, LOG_KEY_TYPE, WIT_KEY.public_key_bytes))
    assert verify_cosignature(text.replace("8\n", "9\n"), parse_signature_line(rendered[:-1]), v) is None


@pytest.mark.parametrize("bad", [
    "example.com/log\n8\n" + base64.b64encode(ROOT).decode() + "\n",            # no signature block
    "example.com/log\n08\n" + base64.b64encode(ROOT).decode() + "\n\n— a AAAAAQ==\n",  # leading zero
    "example.com/log\n8\nnot-base64\n\n— a AAAAAQ==\n",
    "example.com/log\n8\n" + base64.b64encode(ROOT).decode() + "\n\n- a AAAAAQ==\n",  # hyphen, not em dash
    "ex ample\n8\n" + base64.b64encode(ROOT).decode() + "\n\n— a AAAAAQ==\n",  # space in origin
    "example.com/log\n8\n" + base64.b64encode(ROOT).decode()[:-1] + "A\n\n— a AAAAAQ==\n",  # non-canonical b64
])
def test_malformed_notes_and_checkpoints_are_refused(bad):
    with pytest.raises(NoteError):
        parse_checkpoint_text(parse_note(bad).text)


def test_duplicate_name_and_key_id_is_refused():
    text = checkpoint_text(ORIGIN, 8, ROOT)
    line = SignatureLine("a", b"\x00\x01\x02\x03", b"x" * 64).render()
    with pytest.raises(NoteError):
        parse_note(text + "\n" + line + line)


# -- the witness, through the HTTP API ----------------------------------------------------

def _tree(n: int):
    nodes: dict[tuple[int, int], bytes] = {}

    def read(level, index):
        return nodes[(level, index)]

    for i in range(n):
        for level, idx, digest in merkle.appended_nodes(i, merkle.leaf_hash(f"leaf-{i}".encode()), read):
            nodes[(level, idx)] = digest
    return read


def _b64(h: bytes) -> str:
    return base64.b64encode(h).decode()


@pytest.fixture
def witness_app(settings, tmp_path, monkeypatch):
    known = tmp_path / "known-logs.json"
    known.write_text(json.dumps([{"origin": ORIGIN, "vkey": vkey(ORIGIN, LOG_KEY_TYPE, LOG_KEY.public_key_bytes)}]))
    from dataclasses import replace
    settings = replace(settings, witness_logs=str(known), log_origin="histor.test/log",
                       witness_name="histor.test/witness", operator_token="t")
    services = build(settings)
    try:
        yield TestClient(create_app(services)), services
    finally:
        services.close()


def _request(old: int, proof: list[bytes], note: str) -> bytes:
    return (f"old {old}\n" + "".join(_b64(h) + "\n" for h in proof) + "\n" + note).encode()


def test_witness_cosigns_only_what_it_can_prove(witness_app):
    client, services = witness_app
    read = _tree(8)
    root5, root8 = merkle.tree_root(5, read), merkle.tree_root(8, read)
    note5 = sign_checkpoint(LOG_KEY, ORIGIN, 5, root5)
    note8 = sign_checkpoint(LOG_KEY, ORIGIN, 8, root8)
    w_vkey = VerifierKey.parse(vkey("histor.test/witness", COSIGNATURE_V1_TYPE, services.witness.key.public_key_bytes))

    # unknown origin → 404
    stranger = sign_checkpoint(LOG_KEY, "other.example/log", 5, root5)
    assert client.post("/witness/v1/add-checkpoint", content=_request(0, [], stranger)).status_code == 404
    # known origin, wrong key → 403
    other = SigningKey.from_seed(hashlib.sha256(b"other").digest())
    forged = sign_checkpoint(other, ORIGIN, 5, root5)
    assert client.post("/witness/v1/add-checkpoint", content=_request(0, [], forged)).status_code == 403
    # first contact: old 0, no proof → 200 with a cosignature line
    r = client.post("/witness/v1/add-checkpoint", content=_request(0, [], note5))
    assert r.status_code == 200, r.text
    line = parse_signature_line(r.text.rstrip("\n"))
    assert verify_cosignature(parse_note(note5).text, line, w_vkey) is not None
    # old size mismatch → 409 with the size
    r = client.post("/witness/v1/add-checkpoint", content=_request(0, [], note8))
    assert r.status_code == 409 and r.text == "5\n" and r.headers["content-type"].startswith(SIZE_MEDIA)
    # wrong proof → 422
    bad = [bytes(32)] * len(merkle.consistency_proof(5, 8, read))
    assert client.post("/witness/v1/add-checkpoint", content=_request(5, bad, note8)).status_code == 422
    # right proof → 200, and the monitoring endpoint serves the co-signed checkpoint
    proof = merkle.consistency_proof(5, 8, read)
    r = client.post("/witness/v1/add-checkpoint", content=_request(5, proof, note8))
    assert r.status_code == 200, r.text
    served = client.get(f"/witness/v1/logs/{origin_hash(ORIGIN)}/checkpoint")
    assert served.status_code == 200
    note = parse_note(served.text)
    assert parse_checkpoint_text(note.text).tree_size == 8 and len(note.signatures) == 2
    # old above checkpoint → 400; a shrink is a 409 then a 400, never a cosignature
    assert client.post("/witness/v1/add-checkpoint", content=_request(9, [], note8)).status_code == 400
    assert client.post("/witness/v1/add-checkpoint", content=_request(8, [], note5)).status_code == 400
    # unknown origin hash on monitoring → 404
    assert client.get("/witness/v1/logs/" + "0" * 64 + "/checkpoint").status_code == 404


def test_the_log_serves_its_own_head_as_a_checkpoint_and_keeps_cosignatures(witness_app):
    client, services = witness_app
    # an empty log has no checkpoint
    assert client.get("/checkpoint").status_code == 404
    # append two leaves and sign a head
    with services.store.db.transaction() as tx:
        tx.lock_log()
        for i in range(2):
            services.store.append_leaf(tx, merkle.leaf_hash(f"leaf-{i}".encode()))
    sth = services.logbook.publish_sth(timestamp="2026-10-30T00:00:00Z")
    r = client.get("/checkpoint")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    note = parse_note(r.text)
    cp = parse_checkpoint_text(note.text)
    assert cp.origin == "histor.test/log" and cp.tree_size == 2 and cp.root.hex() == sth["rootHash"]
    issuer = client.get("/api/v1/issuer").json()
    assert verify_log_signature(note, VerifierKey.parse(issuer["checkpoint"]["vkey"]))
    assert issuer["witness"]["name"] == "histor.test/witness"
    # store a cosignature line the operator got from a witness
    line = cosign(WIT_KEY, "example.com/witness", note.text, 1761800000).render()
    r = client.post("/api/v1/log/cosignatures", json={"treeSize": 2, "lines": [line.rstrip("\n")]},
                    headers={"X-Histor-Operator": "t"})
    assert r.status_code == 200 and r.json()["stored"] == 1
    assert client.post("/api/v1/log/cosignatures", json={"treeSize": 99, "lines": [line]},
                       headers={"X-Histor-Operator": "t"}).status_code == 404
    assert client.post("/api/v1/log/cosignatures", json={"treeSize": 2, "lines": ["junk"]},
                       headers={"X-Histor-Operator": "t"}).status_code == 400
    assert client.post("/api/v1/log/cosignatures", json={"treeSize": 2, "lines": [line]}).status_code == 401
    served = parse_note(client.get("/checkpoint").text)
    assert [s.name for s in served.signatures] == ["histor.test/log", "example.com/witness"]
    assert client.get("/api/v1/log/checkpoint/2").text == client.get("/checkpoint").text
    assert client.get("/api/v1/log/checkpoint/3").status_code == 404
    # the newest head a witness co-signed, even after the log has moved on
    with services.store.db.transaction() as tx:
        tx.lock_log()
        services.store.append_leaf(tx, merkle.leaf_hash(b"leaf-2"))
    services.logbook.publish_sth(timestamp="2026-10-30T00:10:00Z")
    assert parse_checkpoint_text(parse_note(client.get("/checkpoint").text).text).tree_size == 3
    r = client.get("/api/v1/log/checkpoint/cosigned")
    assert r.status_code == 200 and r.headers["histor-tree-size"] == "2" and r.headers["histor-witnesses"] == "1"
    assert r.text == client.get("/api/v1/log/checkpoint/2").text
    assert [s.name for s in parse_note(r.text).signatures] == ["histor.test/log", "example.com/witness"]


def test_no_cosigned_head_is_a_404(witness_app):
    client, _ = witness_app
    assert client.get("/api/v1/log/checkpoint/cosigned").status_code == 404


def test_known_logs_file_is_validated(tmp_path):
    path = tmp_path / "logs.json"
    path.write_text(json.dumps([{"origin": ORIGIN, "vkey": vkey(ORIGIN, COSIGNATURE_V1_TYPE, LOG_KEY.public_key_bytes)}]))
    with pytest.raises(ValueError):
        load_known_logs(path)
    assert load_known_logs(None) == {}


@pytest.mark.parametrize("size", ["²", "١", "9" * 5000, "9223372036854775808"])
def test_untrusted_sizes_fail_closed(size):
    from histor.witness import _parse_request
    with pytest.raises(NoteError):
        parse_checkpoint_text(f"{ORIGIN}\n{size}\n{base64.b64encode(ROOT).decode()}\n")
    with pytest.raises(NoteError):
        _parse_request(f"old {size}\n\n" + sign_checkpoint(LOG_KEY, ORIGIN, 1, ROOT))


# -- witness-submit: the log side, against a real tlog-witness (this app, witnessing itself) --

def _grow(services, n: int, start: int) -> None:
    with services.store.db.transaction() as tx:
        tx.lock_log()
        for i in range(start, start + n):
            services.store.append_leaf(tx, merkle.leaf_hash(f"leaf-{i}".encode()))
    services.logbook.publish_sth()


def test_witness_submit_verifies_cosignatures_before_keeping_them(witness_app, tmp_path):
    from histor.cosign_cli import WitnessTarget, load_witnesses, submit_one
    from histor.witness import WitnessReply

    client, services = witness_app
    issuer = client.get("/api/v1/issuer").json()
    # the instance witnesses its own log, which is enough to drive the protocol end to end
    log_key = VerifierKey.parse(issuer["checkpoint"]["vkey"])
    services.witness.known = {log_key.name: (log_key,)}
    wkey = VerifierKey.parse(issuer["witness"]["vkey"])
    target = WitnessTarget(url="http://testserver/witness/v1", name=wkey.name, vkeys=(wkey,))

    _grow(services, 2, 0)
    note = client.get("/checkpoint").text
    size, kept, problem = submit_one(client, "http://testserver", note, target, 0)
    assert (size, problem) == (2, "") and len(kept) == 1
    assert verify_cosignature(parse_note(note).text, parse_signature_line(kept[0]), wkey) is not None

    # the log grows; the second submission carries a consistency proof from 2 to 5
    _grow(services, 3, 2)
    note = client.get("/checkpoint").text
    size, kept, problem = submit_one(client, "http://testserver", note, target, 2)
    assert (size, problem) == (5, "") and len(kept) == 1

    # a stale local state is corrected by the witness's 409 and the retry succeeds
    _grow(services, 1, 5)
    note = client.get("/checkpoint").text
    size, kept, problem = submit_one(client, "http://testserver", note, target, 0)
    assert (size, problem) == (6, "") and len(kept) == 1

    # configured with another key under the same name: nothing is kept, and it is reported
    other = SigningKey.from_seed(hashlib.sha256(b"impostor").digest())
    wrong = WitnessTarget(url=target.url, name=wkey.name,
                          vkeys=(VerifierKey(wkey.name, COSIGNATURE_V1_TYPE, other.public_key_bytes),))
    _grow(services, 1, 6)
    note = client.get("/checkpoint").text
    _, kept, problem = submit_one(client, "http://testserver", note, wrong, 6)
    assert kept == [] and "no cosignature under a configured key" in problem

    # a witness that answers with a line under its own name and key id but a bad signature
    bad = SignatureLine(wkey.name, wkey.key_id, struct.pack(">Q", 1) + b"\x00" * 64).render()
    original = services.witness.add_checkpoint
    services.witness.add_checkpoint = lambda body, now=None: WitnessReply(200, bad)
    try:
        _, kept, problem = submit_one(client, "http://testserver", note, target, 6)
    finally:
        services.witness.add_checkpoint = original
    assert kept == [] and "does not verify" in problem

    # the witnesses file refuses a log-type key and a name that disagrees with its vkey
    path = tmp_path / "w.json"
    path.write_text(json.dumps([{"name": wkey.name, "vkey": issuer["witness"]["vkey"], "url": "https://w.example/"}]))
    assert load_witnesses(path)[0].url == "https://w.example"
    path.write_text(json.dumps([{"name": "x", "vkey": issuer["witness"]["vkey"], "url": "https://w.example"}]))
    with pytest.raises(ValueError):
        load_witnesses(path)
    path.write_text(json.dumps([{"vkey": issuer["checkpoint"]["vkey"], "url": "https://w.example"}]))
    with pytest.raises(ValueError):
        load_witnesses(path)


# -- ML-DSA-44 (key type 0x06): verifier keys, checkpoint cosignatures, a witness with two keys ----

def test_cosigned_subtree_is_byte_exact():
    # tlog-cosignature: label[12] || u8 len || cosigner || u64 time || u8 len || origin || u64 start || u64 end || hash
    got = cosigned_subtree("w.example/w1", 1679315147, "example.com/behind-the-sofa", 0, 20852163, ROOT)
    want = (b"subtree/v1\n\x00" + b"\x0c" + b"w.example/w1" + (1679315147).to_bytes(8, "big")
            + b"\x1b" + b"example.com/behind-the-sofa" + (0).to_bytes(8, "big") + (20852163).to_bytes(8, "big") + ROOT)
    assert got == want and len(got) == 12 + 1 + 12 + 8 + 1 + 27 + 8 + 8 + 32
    with pytest.raises(NoteError):
        cosigned_subtree("", 0, "example.com/log", 0, 1, ROOT)
    with pytest.raises(NoteError):
        cosigned_subtree("w", 0, "x" * 256, 0, 1, ROOT)
    with pytest.raises(NoteError):
        cosigned_subtree("w", 0, "example.com/log", 0, 1, ROOT[:31])


@needs_mldsa
def test_mldsa44_vkey_parses_and_wrong_lengths_are_refused():
    pub, _ = _pq_keys()
    text = vkey(PQ_NAME, MLDSA44_TYPE, pub)
    assert len(text.split("+")) > 3  # 1,752 base64 characters: a '+' in the key part is the normal case
    key = VerifierKey.parse(text)
    assert (key.name, key.type_byte, len(key.public_key)) == (PQ_NAME, 6, 1312)
    assert key.key_id == _ref_key_id(PQ_NAME, 6, pub)
    name, hex_id, _ = text.split("+", 2)
    for raw in (b"\x06" + pub[:-1], b"\x06" + pub + b"\x00", b"\x04" + pub, b"\x06" + pub[:32], b"\x07" + pub):
        with pytest.raises(NoteError):
            VerifierKey.parse(f"{name}+{_ref_key_id(name, raw[0], raw[1:]).hex()}+{base64.b64encode(raw).decode()}")
    with pytest.raises(NoteError):  # right key, the id of another name
        VerifierKey.parse(f"{name}+{_ref_key_id('other', 6, pub).hex()}+{base64.b64encode(bytes([6]) + pub).decode()}")
    with pytest.raises(NoteError):
        VerifierKey.parse(f"{name}+{hex_id}+")


@needs_mldsa
def test_mldsa44_cosignature_verifies_and_commits_to_name_time_size_and_root():
    pub, secret = _pq_keys()
    key = VerifierKey(PQ_NAME, MLDSA44_TYPE, pub)
    text = checkpoint_text(ORIGIN, 8, ROOT)
    line = _pq_cosign(secret, pub, PQ_NAME, text, 1795800000)
    assert len(line.signature) == 8 + 2420
    assert verify_cosignature(text, line, key) == 1795800000
    # through the note format: rendered, parsed back, still valid
    note = parse_note(sign_checkpoint(LOG_KEY, ORIGIN, 8, ROOT) + line.render())
    assert verify_cosignature(note.text, note.signatures[1], key) == 1795800000
    # extension lines are not covered (tlog-checkpoint)
    assert verify_cosignature(text + "extra\n", line, key) == 1795800000
    # everything inside CosignedSubtree is
    assert verify_cosignature(checkpoint_text(ORIGIN, 9, ROOT), line, key) is None
    assert verify_cosignature(checkpoint_text(ORIGIN, 8, hashlib.sha256(b"x").digest()), line, key) is None
    assert verify_cosignature(checkpoint_text("example.com/other", 8, ROOT), line, key) is None
    later = SignatureLine(line.name, line.key_id, struct.pack(">Q", 1795800001) + line.signature[8:])
    assert verify_cosignature(text, later, key) is None
    # the cosigner name is signed: the same key under another name does not carry the signature over
    other = VerifierKey("example.com/other-witness", MLDSA44_TYPE, pub)
    moved = SignatureLine(other.name, other.key_id, line.signature)
    assert verify_cosignature(text, moved, other) is None
    # damaged, cut and padded signatures, and a text that is no checkpoint
    flipped = bytearray(line.signature)
    flipped[100] ^= 0x40
    assert verify_cosignature(text, SignatureLine(line.name, line.key_id, bytes(flipped)), key) is None
    assert verify_cosignature(text, SignatureLine(line.name, line.key_id, line.signature[:-1]), key) is None
    assert verify_cosignature(text, SignatureLine(line.name, line.key_id, line.signature + b"\x00"), key) is None
    assert verify_cosignature(text, SignatureLine(line.name, line.key_id, b"\x00" * 7), key) is None
    assert verify_cosignature("not a checkpoint\n", line, key) is None
    # another ML-DSA-44 key, an Ed25519 key with the same id bytes forced on it
    pub2, _ = _pq_keys(b"second")
    assert verify_cosignature(text, line, VerifierKey(PQ_NAME, MLDSA44_TYPE, pub2)) is None
    assert verify_cosignature(text, line, VerifierKey(PQ_NAME, COSIGNATURE_V1_TYPE, WIT_KEY.public_key_bytes)) is None
    # an Ed25519 cosignature is not an ML-DSA-44 one and the other way round
    ed = cosign(WIT_KEY, PQ_NAME, text, 1795800000)
    assert verify_cosignature(text, SignatureLine(PQ_NAME, key.key_id, ed.signature), key) is None


@needs_mldsa
def test_mldsa44_garbage_signatures_never_raise():
    pub, _ = _pq_keys()
    key = VerifierKey(PQ_NAME, MLDSA44_TYPE, pub)
    text = checkpoint_text(ORIGIN, 8, ROOT)
    for i in range(24):
        junk = hashlib.shake_256(bytes([i])).digest(8 + 2420)
        assert verify_cosignature(text, SignatureLine(PQ_NAME, key.key_id, junk), key) is None
    for fill in (b"\x00", b"\xff"):
        assert verify_cosignature(text, SignatureLine(PQ_NAME, key.key_id, fill * (8 + 2420)), key) is None


def test_mldsa44_without_the_library_is_not_reported_as_invalid(monkeypatch, tmp_path):
    import builtins

    from histor.cosign_cli import load_witnesses
    real_import = builtins.__import__

    def no_dilithium(name, *args, **kwargs):
        if name.startswith("dilithium_py"):
            raise ImportError("no dilithium-py here")
        return real_import(name, *args, **kwargs)

    pub = hashlib.shake_256(b"any 1312 bytes").digest(1312)
    key = VerifierKey(PQ_NAME, MLDSA44_TYPE, pub)
    text = checkpoint_text(ORIGIN, 8, ROOT)
    line = SignatureLine(PQ_NAME, key.key_id, b"\x00" * (8 + 2420))
    monkeypatch.setattr(builtins, "__import__", no_dilithium)
    assert not mldsa44_available()
    assert VerifierKey.parse(vkey(PQ_NAME, MLDSA44_TYPE, pub)) == key  # reading a key needs no library
    with pytest.raises(MLDSAUnavailable):
        verify_cosignature(text, line, key)
    # both files that may name such a key refuse it at load, with the reason
    path = tmp_path / "w.json"
    path.write_text(json.dumps([{"vkey": vkey(PQ_NAME, MLDSA44_TYPE, pub), "url": "https://w.example"}]))
    with pytest.raises(MLDSAUnavailable):
        load_witnesses(path)
    path.write_text(json.dumps([{"origin": PQ_NAME, "vkey": vkey(PQ_NAME, MLDSA44_TYPE, pub)}]))
    with pytest.raises(MLDSAUnavailable):
        load_known_logs(path)


@needs_mldsa
def test_witness_submit_keeps_every_line_under_a_listed_key(witness_app, tmp_path):
    """A witness that signs with an Ed25519 key and an ML-DSA-44 key under one name: both lines are
    verified and kept, the log stores both and serves both, and it still counts as one witness."""
    from histor.cosign_cli import load_witnesses, submit_one
    from histor.witness import WitnessReply

    client, services = witness_app
    issuer = client.get("/api/v1/issuer").json()
    log_key = VerifierKey.parse(issuer["checkpoint"]["vkey"])
    services.witness.known = {log_key.name: (log_key,)}
    wkey = VerifierKey.parse(issuer["witness"]["vkey"])
    pub, secret = _pq_keys()
    pq_key = VerifierKey(wkey.name, MLDSA44_TYPE, pub)
    unlisted_pub, unlisted_secret = _pq_keys(b"a key the file does not list")

    original = services.witness.add_checkpoint
    extra: list = []

    def both(body, now=None):
        reply = original(body, now=now)
        if reply.status != 200:
            return reply
        text = parse_note(body.split("\n\n", 1)[1]).text
        return WitnessReply(200, reply.body + "".join(make(text) for make in extra))

    services.witness.add_checkpoint = both
    extra.append(lambda text: _pq_cosign(secret, pub, wkey.name, text, 1795800000).render())
    extra.append(lambda text: _pq_cosign(unlisted_secret, unlisted_pub, wkey.name, text, 1795800000).render())

    path = tmp_path / "w.json"
    path.write_text(json.dumps([{"name": wkey.name, "vkey": issuer["witness"]["vkey"],
                                 "vkeys": [vkey(wkey.name, MLDSA44_TYPE, pub)], "url": "http://testserver/witness/v1"}]))
    target = load_witnesses(path)[0]
    assert [k.type_byte for k in target.vkeys] == [COSIGNATURE_V1_TYPE, MLDSA44_TYPE]

    _grow(services, 2, 0)
    note = client.get("/checkpoint").text
    size, kept, problem = submit_one(client, "http://testserver", note, target, 0)
    assert (size, problem) == (2, "") and len(kept) == 2  # the line under the unlisted key is dropped
    text = parse_note(note).text
    assert verify_cosignature(text, parse_signature_line(kept[0]), wkey) is not None
    assert verify_cosignature(text, parse_signature_line(kept[1]), pq_key) == 1795800000

    # the log keeps both lines of the one witness and serves a note that still parses
    r = client.post("/api/v1/log/cosignatures", json={"treeSize": 2, "lines": kept}, headers={"X-Histor-Operator": "t"})
    assert r.status_code == 200 and r.json()["stored"] == 2
    served = parse_note(client.get("/checkpoint").text)
    assert [s.name for s in served.signatures] == [log_key.name, wkey.name, wkey.name]
    assert {s.key_id for s in served.signatures[1:]} == {wkey.key_id, pq_key.key_id}
    assert sum(verify_cosignature(served.text, s, pq_key) is not None for s in served.signatures) == 1
    assert client.get("/api/v1/log/checkpoint/cosigned").headers["histor-witnesses"] == "1"
    # a repeat of one key's line replaces that line only
    again = _pq_cosign(secret, pub, wkey.name, text, 1795800500).render()
    assert client.post("/api/v1/log/cosignatures", json={"treeSize": 2, "lines": [again]},
                       headers={"X-Histor-Operator": "t"}).json()["stored"] == 1
    served = parse_note(client.get("/checkpoint").text)
    assert len(served.signatures) == 3
    assert [verify_cosignature(served.text, s, pq_key) for s in served.signatures if s.key_id == pq_key.key_id] \
        == [1795800500]
    assert any(s.key_id == wkey.key_id for s in served.signatures)

    # an ML-DSA-44 line under a listed key that does not verify is a failure; the good Ed25519 line is kept
    _grow(services, 1, 2)
    note = client.get("/checkpoint").text
    extra[0] = lambda text: SignatureLine(wkey.name, pq_key.key_id, b"\x00" * (8 + 2420)).render()
    _, kept, problem = submit_one(client, "http://testserver", note, target, 2)
    assert len(kept) == 1 and f"key {pq_key.key_id.hex()} does not verify" in problem
    services.witness.add_checkpoint = original

    # the file refuses the same key twice and a second key under another name
    path.write_text(json.dumps([{"vkey": issuer["witness"]["vkey"], "vkeys": [issuer["witness"]["vkey"]],
                                 "url": "https://w.example"}]))
    with pytest.raises(ValueError):
        load_witnesses(path)
    path.write_text(json.dumps([{"name": wkey.name, "vkey": issuer["witness"]["vkey"],
                                 "vkeys": [vkey("example.com/else", MLDSA44_TYPE, pub)], "url": "https://w.example"}]))
    with pytest.raises(ValueError):
        load_witnesses(path)


@needs_mldsa
def test_witness_cosigns_a_log_that_authenticates_itself_with_mldsa44(witness_app, tmp_path):
    """tlog-checkpoint: a log may authenticate itself with an ML-DSA-44 checkpoint cosignature under
    its origin. HISTOR as a witness accepts such a log when its type-0x06 key is the configured one."""
    client, services = witness_app
    pub, secret = _pq_keys(b"a log's own ML-DSA-44 key")
    origin = "example.com/pq-log"
    path = tmp_path / "logs.json"
    path.write_text(json.dumps([{"origin": origin, "vkey": vkey(origin, MLDSA44_TYPE, pub)}]))
    services.witness.known = load_known_logs(path)
    read = _tree(3)
    root = merkle.tree_root(3, read)
    text = checkpoint_text(origin, 3, root)

    def note_with(line: SignatureLine) -> str:
        return Note(text, (line,)).render()

    good = _pq_cosign(secret, pub, origin, text, 1795800000)
    bad = SignatureLine(good.name, good.key_id, good.signature[:-1] + bytes([good.signature[-1] ^ 1]))
    r = client.post("/witness/v1/add-checkpoint", content=_request(0, [], note_with(bad)))
    assert r.status_code == 403
    # signed by a key the witness does not hold for this origin: ignored, so nothing trusted is left
    stranger_pub, stranger_secret = _pq_keys(b"stranger")
    r = client.post("/witness/v1/add-checkpoint",
                    content=_request(0, [], note_with(_pq_cosign(stranger_secret, stranger_pub, origin, text, 1))))
    assert r.status_code == 403
    r = client.post("/witness/v1/add-checkpoint", content=_request(0, [], note_with(good)))
    assert r.status_code == 200
    wkey = VerifierKey.parse(client.get("/api/v1/issuer").json()["witness"]["vkey"])
    assert verify_cosignature(text, parse_signature_line(r.text.rstrip("\n")), wkey) is not None


# -- the log's own ML-DSA-44 line on its checkpoints -----------------------------------------------

@needs_mldsa
def test_the_log_adds_its_own_mldsa44_line_from_the_head_after_the_key_was_made(settings, tmp_path):
    from dataclasses import replace

    from histor.keys import KeyMismatch

    base = replace(settings, log_origin="histor.test/log", witness_name="histor.test/witness", operator_token="t")
    # A log that already has a head before it gets the key.
    services = build(base)
    try:
        _grow(services, 2, 0)
        client = TestClient(create_app(services))
        before = client.get("/checkpoint").text
        assert len(parse_note(before).signatures) == 1
        assert "mldsa44" not in client.get("/api/v1/issuer").json()["checkpoint"]
    finally:
        services.close()

    on = replace(base, checkpoint_mldsa44=True)
    services = build(on)
    try:
        client = TestClient(create_app(services))
        issuer = client.get("/api/v1/issuer").json()["checkpoint"]
        assert issuer["mldsa44"]["fromTreeSize"] == 3
        pq_key = VerifierKey.parse(issuer["mldsa44"]["vkey"])
        log_key = VerifierKey.parse(issuer["vkey"])
        assert (pq_key.name, pq_key.type_byte) == ("histor.test/log", MLDSA44_TYPE) and pq_key.key_id != log_key.key_id
        # the head that predates the key is served as it was
        assert client.get("/checkpoint").text == before
        _grow(services, 1, 2)
        sth = client.get("/api/v1/log/sth").json()
        text = client.get("/checkpoint").text
        note = parse_note(text)
        assert [s.name for s in note.signatures] == ["histor.test/log", "histor.test/log"]
        assert verify_log_signature(note, log_key)
        when = verify_cosignature(note.text, note.signatures[1], pq_key)
        assert when is not None
        # the time on the line is the head's own, and the line is the same bytes every time
        import datetime as _dt
        assert when == int(_dt.datetime.fromisoformat(sth["timestamp"].replace("Z", "+00:00")).timestamp())
        assert client.get("/checkpoint").text == text == client.get("/api/v1/log/checkpoint/3").text
        assert client.get("/api/v1/log/checkpoint/2").text == before
        # a witness line goes after the log's two, and the note still parses
        line = cosign(WIT_KEY, "example.com/witness", note.text, 1795800000).render()
        assert client.post("/api/v1/log/cosignatures", json={"treeSize": 3, "lines": [line]},
                           headers={"X-Histor-Operator": "t"}).status_code == 200
        served = parse_note(client.get("/api/v1/log/checkpoint/cosigned").text)
        assert [s.name for s in served.signatures] == ["histor.test/log", "histor.test/log", "example.com/witness"]
        assert client.get("/api/v1/log/checkpoint/cosigned").headers["histor-witnesses"] == "1"
        first_vkey = issuer["mldsa44"]["vkey"]
        key_file = on.checkpoint_mldsa44_key_path
        assert key_file.stat().st_mode & 0o777 == 0o600 and key_file.stat().st_size == 32
    finally:
        services.close()

    # a restart keeps the key and the first size
    services = build(on)
    try:
        again = TestClient(create_app(services)).get("/api/v1/issuer").json()["checkpoint"]["mldsa44"]
        assert again == {"vkey": first_vkey, "fromTreeSize": 3}
    finally:
        services.close()
    # the key file gone, or another key in its place: the log refuses to start
    kept = key_file.read_bytes()
    key_file.unlink()
    with pytest.raises(KeyMismatch):
        build(on)
    key_file.write_bytes(hashlib.sha256(b"another key").digest())
    key_file.chmod(0o600)
    with pytest.raises(KeyMismatch):
        build(on)
    key_file.write_bytes(kept)
    # and with the setting off again the log serves without the line
    services = build(base)
    try:
        off = parse_note(TestClient(create_app(services)).get("/checkpoint").text)
        assert [(s.name, len(s.signature)) for s in off.signatures] == [("histor.test/log", 64), ("example.com/witness", 72)]
    finally:
        services.close()


@needs_mldsa
def test_a_witness_cosigns_a_checkpoint_that_carries_the_logs_mldsa44_line(settings, tmp_path):
    """The note sent to a witness has two lines under the log's name. A witness that knows the
    Ed25519 key ignores the other (signed-note: unknown keys are ignored) and cosigns."""
    from dataclasses import replace

    from histor.cosign_cli import WitnessTarget, submit_one

    on = replace(settings, log_origin="histor.test/log", witness_name="histor.test/witness", operator_token="t",
                 checkpoint_mldsa44=True)
    services = build(on)
    try:
        client = TestClient(create_app(services))
        issuer = client.get("/api/v1/issuer").json()
        log_key = VerifierKey.parse(issuer["checkpoint"]["vkey"])
        services.witness.known = {log_key.name: (log_key,)}
        wkey = VerifierKey.parse(issuer["witness"]["vkey"])
        _grow(services, 2, 0)
        note = client.get("/checkpoint").text
        assert len(parse_note(note).signatures) == 2
        size, kept, problem = submit_one(client, "http://testserver", note,
                                         WitnessTarget(url="http://testserver/witness/v1", name=wkey.name, vkeys=(wkey,)), 0)
        assert (size, problem) == (2, "") and len(kept) == 1
        # a witness configured with the log's ML-DSA-44 key alone accepts the same note
        pq_key = VerifierKey.parse(issuer["checkpoint"]["mldsa44"]["vkey"])
        services.witness.known = {pq_key.name: (pq_key,)}
        _grow(services, 1, 2)
        note = client.get("/checkpoint").text
        r = client.post("/witness/v1/add-checkpoint", content=_request(2, [bytes.fromhex(h) for h in client.get(
            "/api/v1/log/proof/consistency", params={"first": 2, "second": 3}).json()["proof"]], note))
        assert r.status_code == 200
    finally:
        services.close()
