"""histor-tlog/2 §3.4: the successor and predecessor leaves that tie a forked log to the log that follows it."""

from __future__ import annotations

import hashlib
import json

import pytest
from awr import SigningKey, canonicalize, verify_document
from fastapi.testclient import TestClient

from histor import merkle
from histor.app import create_app
from histor.checkpoint import COSIGNATURE_V1_TYPE, LOG_KEY_TYPE, cosign, parse_note, sign_checkpoint, vkey
from histor.lineage import PREDECESSOR, SUCCESSOR, LineageError, record, verify_checkpoint
from histor.logbook import LogFrozen
from histor.service import build

OLD = "old.example.com/log"
OLD_KEY = SigningKey.from_seed(hashlib.sha256(b"old log").digest())
OLD_VKEY = vkey(OLD, LOG_KEY_TYPE, OLD_KEY.public_key_bytes)
WITNESSES = {name: SigningKey.from_seed(hashlib.sha256(name.encode()).digest())
             for name in ("w1.example/witness", "w2.example/witness", "w3.example/witness")}
WITNESS_VKEYS = [vkey(n, COSIGNATURE_V1_TYPE, k.public_key_bytes) for n, k in WITNESSES.items()]
ROOT = hashlib.sha256(b"final root").digest()


def final_checkpoint(*, signers=("w1.example/witness", "w2.example/witness"), size: int = 4458015) -> str:
    note = parse_note(sign_checkpoint(OLD_KEY, OLD, size, ROOT))
    lines = [cosign(WITNESSES[n], n, note.text, 1765600000 + i).render() for i, n in enumerate(signers)]
    return sign_checkpoint(OLD_KEY, OLD, size, ROOT) + "".join(lines)


def _root(head: dict) -> bytes:
    root = head["rootHash"]
    return bytes.fromhex(root) if len(root) == 64 else __import__("base64").b64decode(root)


@pytest.fixture
def log(settings):
    services = build(settings)
    yield services
    services.close()


def test_predecessor_leaf_is_proven_and_served(log):
    other = verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2)
    assert [c["name"] for c in other.cosigners] == ["w1.example/witness", "w2.example/witness"]
    out = record(log, PREDECESSOR, other, issued_at="2026-12-20T10:00:00Z")
    assert out["leafIndex"] == 0 and out["treeSize"] == 1

    client = TestClient(create_app(log))
    doc = client.get(f"/api/v1/labels/{out['id']}").json()
    assert verify_document(doc)["valid"]
    assert "HistorLogLineage" in doc["type"]
    detail = doc["credentialSubject"]["historLineage"]
    assert detail["relation"] == "predecessor" and detail["log"]["origin"] == OLD
    assert detail["checkpoint"]["treeSize"] == 4458015
    assert parse_note(detail["checkpoint"]["note"]).text.startswith(f"{OLD}\n4458015\n")
    entry = client.get("/api/v1/log/entries", params={"start": 0, "end": 1}).json()["entries"][0]
    assert entry["methodShort"] == "predecessor" and entry["target_id"] is None
    # The leaf hash is the served document's, so its proof checks like a label's.
    head = log.store.latest_sth()
    path = [bytes.fromhex(h) for h in log.logbook.inclusion(0, head["treeSize"])]
    leaf = merkle.leaf_hash(canonicalize(doc))
    assert merkle.verify_inclusion(leaf, 0, head["treeSize"], path, _root(head))


def test_one_predecessor_only(log):
    other = verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2)
    record(log, PREDECESSOR, other)
    with pytest.raises(LineageError, match="already"):
        record(log, PREDECESSOR, other)
    assert log.store.tree_size() == 1


def test_refuses_what_it_cannot_verify():
    good = final_checkpoint()
    with pytest.raises(LineageError, match="witness"):
        verify_checkpoint(good, [OLD_VKEY], WITNESS_VKEYS, min_cosigners=3)
    other_key = vkey(OLD, LOG_KEY_TYPE, SigningKey.from_seed(b"\1" * 32).public_key_bytes)
    with pytest.raises(LineageError, match="no valid signature"):
        verify_checkpoint(good, [other_key], WITNESS_VKEYS)
    with pytest.raises(LineageError, match="not named"):
        verify_checkpoint(good, [vkey("elsewhere.example/log", LOG_KEY_TYPE, OLD_KEY.public_key_bytes)])
    # A configured witness whose line does not verify is an error, not a skipped line.
    note = parse_note(good)
    forged = cosign(WITNESSES["w1.example/witness"], "w1.example/witness", "other\n1\n" + note.text.split("\n", 2)[2],
                    1765600000).render()
    bad = sign_checkpoint(OLD_KEY, OLD, 4458015, ROOT) + forged
    with pytest.raises(LineageError, match="does not verify"):
        verify_checkpoint(bad, [OLD_VKEY], WITNESS_VKEYS)
    # A line under a key nobody configured is ignored.
    assert verify_checkpoint(good, [OLD_VKEY], WITNESS_VKEYS[2:]).cosigners == ()


def test_successor_leaf_freezes_the_log(log):
    new_key = SigningKey.from_seed(hashlib.sha256(b"new log").digest())
    new_vkey = vkey("new.example.com/log/v2", LOG_KEY_TYPE, new_key.public_key_bytes)
    successor = verify_checkpoint(sign_checkpoint(new_key, "new.example.com/log/v2", 3, ROOT), [new_vkey])
    out = record(log, SUCCESSOR, successor)
    head = log.store.latest_sth()
    assert head["treeSize"] == out["leafIndex"] + 1
    doc = json.loads(log.store.label(out["id"])["body"])
    assert doc["credentialSubject"]["historLineage"]["log"]["vkeys"] == [new_vkey]
    with log.store.db.transaction() as tx, pytest.raises(LogFrozen):
        log.logbook.append(tx, doc, target_id=None)
    assert log.store.tree_size() == head["treeSize"]


def test_dry_run_appends_nothing(log):
    other = verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2)
    out = record(log, PREDECESSOR, other, dry_run=True)
    assert out["dryRun"] and verify_document(out["document"])["valid"]
    assert log.store.tree_size() == 0


def test_a_log_is_not_its_own_predecessor(log):
    own = log.settings.checkpoint_origin
    k = log.key
    note = sign_checkpoint(k, own, 0, hashlib.sha256(b"").digest())
    other = verify_checkpoint(note, [vkey(own, LOG_KEY_TYPE, k.public_key_bytes)])
    with pytest.raises(LineageError, match="own"):
        record(log, SUCCESSOR, other)
