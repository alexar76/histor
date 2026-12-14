"""The shared TLS client context (histor.tls): built once, verifying, and the one the per-read clients use."""

from __future__ import annotations

import ssl
import threading

import httpx
import pytest

from histor import tls
from histor.mcpclient import McpReader


@pytest.fixture
def fresh(monkeypatch):
    monkeypatch.setattr(tls, "_context", None)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    return monkeypatch


def test_one_verifying_context_for_every_thread(fresh):
    seen = []
    threads = [threading.Thread(target=lambda: seen.append(tls.client_context())) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len({id(c) for c in seen}) == 1
    ctx = seen[0]
    assert ctx is tls.client_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
    assert ctx.cert_store_stats()["x509_ca"] > 0


def test_ssl_cert_file_is_honoured_as_httpx_does(fresh, tmp_path):
    import certifi

    bundle = tmp_path / "ca.pem"
    bundle.write_bytes(open(certifi.where(), "rb").read().split(b"-----END CERTIFICATE-----")[0]
                       + b"-----END CERTIFICATE-----\n")
    fresh.setenv("SSL_CERT_FILE", str(bundle))
    assert tls.client_context().cert_store_stats()["x509_ca"] == 1


def test_per_read_clients_get_the_shared_context(fresh):
    ctx = tls.client_context()
    client = McpReader(timeout=5)._client()
    try:
        assert client._transport._pool._ssl_context is ctx
    finally:
        client.close()
    with httpx.Client(verify=tls.client_context()) as other:
        assert other._transport._pool._ssl_context is ctx
