from __future__ import annotations

import json
from dataclasses import replace

import httpx
import pytest
from awr import SigningKey
from fastapi.testclient import TestClient

from histor import merkle
from histor.checkpoint import COSIGNATURE_V1_TYPE, LOG_KEY_TYPE, origin_hash, sign_checkpoint, vkey
from histor.db import open_backend
from histor.head_guard import HeadGuard, HeadGuardError
from histor.keys import KeyMismatch, write_head_marker
from histor.logbook import PENDING_DURABLE_STH, WalDurabilityError
from histor.migrations import apply_migrations
from histor.service import build
from histor.store import Store
from histor.witness import Witness
from histor.witness_api import create_witness_app


def append(service, *labels):
    with service.backend.transaction() as tx:
        tx.lock_log()
        for label in labels:
            Store.append_leaf(tx, merkle.leaf_hash(label.encode()))


@pytest.fixture
def independent_witness(settings, tmp_path, monkeypatch):
    proposal = SigningKey.from_seed(b"p" * 32)
    witness_key = SigningKey.from_seed(b"w" * 32)
    witness_vkey = vkey("test-witness", COSIGNATURE_V1_TYPE, witness_key.public_key_bytes)
    guarded = replace(settings, head_witness_url="https://witness.example/v1", head_witness_vkey=witness_vkey)
    guarded.data_dir.mkdir()
    guarded.head_proposal_key_path.write_bytes(b"p" * 32)
    guard = HeadGuard(guarded.head_witness_url, witness_vkey, settings.checkpoint_origin, proposal)

    backend = open_backend(tmp_path / "independent.sqlite3")
    apply_migrations(backend)
    witness = Witness(Store(backend), witness_key, "test-witness", {guard.origin: (guard.proposal_verifier,)})
    client = httpx.Client
    faults = {}

    def handle(request):
        if request.method == "GET":
            assert request.url.path == f"/v1/logs/{origin_hash(guard.origin)}/checkpoint"
            note = witness.checkpoint_for(origin_hash(guard.origin))
            return httpx.Response(200, text=note) if note is not None else httpx.Response(404)
        assert request.url.path == "/v1/add-checkpoint"
        if before_post := faults.get("before_post"):
            before_post()
        result = witness.add_checkpoint(request.content.decode())
        if faults.get("lose_reply"):
            raise httpx.ReadTimeout("response lost after processing", request=request)
        return httpx.Response(result.status, text=result.body)

    monkeypatch.setattr("histor.head_guard.httpx.Client",
                        lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs))

    def bootstrap(size, root):
        note = sign_checkpoint(proposal, guard.origin, size, bytes.fromhex(root))
        assert witness.add_checkpoint(f"old 0\n\n{note}").status == 200

    yield guarded, witness, guard, bootstrap, faults
    backend.close()


def test_full_restore_with_matching_old_marker_is_refused(settings, independent_witness):
    guarded, witness, guard, bootstrap, _ = independent_witness
    service = build(settings)
    append(service, "common")
    first = service.logbook.publish_sth()
    service.close()
    bootstrap(1, first["rootHash"])

    service = build(guarded, serving=True)
    append(service, "accepted")
    assert service.logbook.publish_sth()["treeSize"] == 2
    assert witness.state(guard.origin)["tree_size"] == 2
    with service.backend.transaction() as tx:
        tx.execute("DELETE FROM sths WHERE tree_size > 1")
        tx.execute("DELETE FROM log_nodes WHERE level > 0 OR idx > 0")
        tx.execute("DELETE FROM meta WHERE key = 'head_witness_vkey'")
    service.close()
    write_head_marker(settings.head_marker_path, 1, first["rootHash"])

    service = build(settings)
    assert service.store.latest_sth() == first  # the restored key, marker and database agree
    service.close()
    with pytest.raises(HeadGuardError, match="behind the independent head"):
        build(guarded, serving=True)

    # Even a CLI that does not serve HTTP must refuse to publish a differently grown branch.
    service = build(guarded)
    append(service, "alternative", "extra")
    with pytest.raises(HeadGuardError, match="does not extend the independent head"):
        service.logbook.publish_sth()
    assert service.store.latest_sth() == first
    service.close()


def test_guard_is_required_after_enrollment_and_recovers_a_lost_reply(settings, independent_witness):
    guarded, witness, guard, bootstrap, faults = independent_witness
    bootstrap(0, merkle.EMPTY_ROOT.hex())
    service = build(guarded, serving=True)
    append(service, "first")
    faults["lose_reply"] = True
    with pytest.raises(HeadGuardError, match="unavailable"):
        service.logbook.publish_sth()
    assert witness.state(guard.origin)["tree_size"] == 1
    assert service.store.latest_sth() is None
    service.close()

    with pytest.raises(HeadGuardError, match="requires the configured head witness"):
        build(settings)
    faults.clear()
    recovered = build(guarded, serving=True)
    assert recovered.store.latest_sth()["treeSize"] == 1
    recovered.close()


def test_unseeded_witness_cannot_begin_signing(settings, independent_witness):
    guarded, _, _, _, _ = independent_witness
    with pytest.raises(HeadGuardError, match=r"refused GET \(404\)"):
        build(guarded, serving=True)


def test_a_witness_older_than_the_last_published_head_is_refused(settings, independent_witness):
    guarded, _, _, bootstrap, _ = independent_witness
    service = build(settings)
    append(service, "already published")
    service.logbook.publish_sth()
    service.close()
    bootstrap(0, merkle.EMPTY_ROOT.hex())

    with pytest.raises(HeadGuardError, match="witness is behind the last published head"):
        build(guarded, serving=True)


def test_wal_must_be_durable_before_the_witness_reserves_a_new_head(settings, independent_witness, monkeypatch):
    guarded, witness, guard, bootstrap, _ = independent_witness
    bootstrap(0, merkle.EMPTY_ROOT.hex())
    service = build(guarded, serving=True)
    append(service, "first")
    first = service.logbook.publish_sth()

    def offline(tx, slot):
        assert slot == "test_slot"
        raise WalDurabilityError("receiver is offline")

    monkeypatch.setattr("histor.logbook.require_durable_wal", offline)
    service.logbook.wal_durable_slot = "test_slot"
    assert service.logbook.publish_sth() == first
    append(service, "pending")
    with pytest.raises(WalDurabilityError, match="receiver is offline"):
        service.logbook.publish_sth()
    assert service.store.latest_sth() == first
    assert witness.state(guard.origin)["tree_size"] == 1
    service.close()


def test_a_staged_signature_waits_for_off_host_wal_before_publication(settings, independent_witness, monkeypatch):
    guarded, witness, guard, bootstrap, _ = independent_witness
    bootstrap(0, merkle.EMPTY_ROOT.hex())
    service = build(guarded, serving=True)
    append(service, "first")
    first = service.logbook.publish_sth()

    def offline_after_signing(tx, slot):
        if service.store.get_meta(PENDING_DURABLE_STH):
            raise WalDurabilityError("signature WAL not yet durable")

    monkeypatch.setattr("histor.logbook.require_durable_wal", offline_after_signing)
    service.logbook.wal_durable_slot = "test_slot"
    append(service, "next")
    with pytest.raises(WalDurabilityError, match="signature WAL not yet durable"):
        service.logbook.publish_sth(timestamp="2026-12-11T08:00:00Z")
    pending = json.loads(service.store.get_meta(PENDING_DURABLE_STH))
    assert pending["treeSize"] == 2
    assert service.store.latest_sth() == first
    assert witness.state(guard.origin)["tree_size"] == 2

    monkeypatch.setattr("histor.logbook.require_durable_wal", lambda tx, slot: None)
    assert service.logbook.publish_sth(timestamp="2026-12-11T08:01:00Z") == pending
    assert service.store.latest_sth() == pending
    assert service.store.get_meta(PENDING_DURABLE_STH) is None
    service.close()


def test_a_concurrent_reservation_wins_before_the_public_issuer_signs(settings, independent_witness, monkeypatch):
    guarded, witness, guard, bootstrap, faults = independent_witness
    bootstrap(0, merkle.EMPTY_ROOT.hex())
    service = build(guarded, serving=True)
    append(service, "candidate")
    competing_root = merkle.leaf_hash(b"competing candidate")
    competing = sign_checkpoint(guard.proposal_key, guard.origin, 1, competing_root)

    def competing_writer():
        assert witness.add_checkpoint(f"old 0\n\n{competing}").status == 200

    def unexpected_signature(*args):
        pytest.fail("the public issuer signed a head without independent approval")

    faults["before_post"] = competing_writer
    monkeypatch.setattr("histor.logbook.sign_document", unexpected_signature)
    with pytest.raises(HeadGuardError, match=r"refused POST \(409\)"):
        service.logbook.publish_sth()
    assert service.store.latest_sth() is None
    service.close()


def test_local_marker_rejects_a_larger_but_different_tree(settings):
    service = build(settings)
    append(service, "different", "second")
    service.logbook.publish_sth()
    service.close()
    write_head_marker(settings.head_marker_path, 1, merkle.leaf_hash(b"original").hex())

    with pytest.raises(KeyMismatch, match="history differs"):
        build(settings)


def test_standalone_witness_persists_its_checkpoint_across_restart(tmp_path, monkeypatch):
    import json

    origin = "test.example/log/head-guard"
    proposal = SigningKey.from_seed(b"p" * 32)
    proposal_vkey = vkey(origin, LOG_KEY_TYPE, proposal.public_key_bytes)
    (tmp_path / "known-logs.json").write_text(json.dumps([{"origin": origin, "vkey": proposal_vkey}]))
    (tmp_path / "witness.key").write_bytes(b"w" * 32)
    monkeypatch.setenv("HISTOR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HISTOR_WITNESS_NAME", "test-witness")

    checkpoint = sign_checkpoint(proposal, origin, 1, merkle.leaf_hash(b"first"))
    with TestClient(create_witness_app()) as client:
        assert client.post("/witness/v1/add-checkpoint", content=f"old 0\n\n{checkpoint}").status_code == 200

    with TestClient(create_witness_app()) as restarted:
        response = restarted.get(f"/witness/v1/logs/{origin_hash(origin)}/checkpoint")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert checkpoint in response.text
        assert restarted.post("/witness/v1/add-checkpoint", content=f"old 0\n\n{checkpoint}").status_code == 409


def test_durable_wal_waits_for_the_flush_position_not_the_insert_position():
    """The insert position counts WAL of uncommitted transactions, which the receiver cannot have; waiting on it
    made every remote polling run fail from 2026-12-11 to 2026-12-13. Committed appends are covered by the flush
    position (synchronous_commit on)."""
    from histor.logbook import require_durable_wal

    class FakeTx:
        def __init__(self):
            self.sql = []

        def execute(self, sql, params=()):
            self.sql.append(sql)

        def one(self, sql, params=()):
            self.sql.append(sql)
            if "AS lsn" in sql:
                return {"lsn": "6A/10"}
            return {"?column?": 1}

    tx = FakeTx()
    require_durable_wal(tx, "histor_wal_replica", wait_s=0.1)
    assert "pg_current_wal_flush_lsn()" in tx.sql[0]
    assert "insert_lsn" not in " ".join(tx.sql)

