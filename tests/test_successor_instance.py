"""A successor log published under the original's public base (histor-tlog/2 §3.4, HISTOR 0.14.17).

Log v2 (origin logs.modelmarket.dev/log/v2) takes over histor.modelmarket.dev's pages and API. Its checkpoint and
tiles stay where its origin says, its witness stays with the original instance, and a server's record points to the
server's earlier history in the predecessor log.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from histor.app import create_app
from histor.config import load_settings
from histor.lineage import PREDECESSOR, record, verify_checkpoint
from tests.conftest import make_target, tool
from tests.test_lineage import OLD, OLD_VKEY, WITNESS_VKEYS, final_checkpoint

PUBLIC = "https://histor.example.com"
ORIGIN = "logs.example.com/log/v2"


@pytest.fixture
def successor_env(monkeypatch):
    monkeypatch.setenv("HISTOR_PUBLIC_BASE", PUBLIC)
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", ORIGIN)
    monkeypatch.setenv("HISTOR_WITNESS", "0")
    monkeypatch.setenv("HISTOR_PREDECESSOR_BASE", PUBLIC + "/log/")


def test_the_log_path_follows_the_origin_not_the_public_base(monkeypatch, tmp_path):
    monkeypatch.setenv("HISTOR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HISTOR_PUBLIC_BASE", PUBLIC)
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", ORIGIN)
    s = load_settings()
    assert s.log_path == "/log/v2" and s.log_url == "https://logs.example.com/log/v2"
    monkeypatch.setenv("HISTOR_LOG_ORIGIN", "histor.example.com/log")
    s = load_settings()
    assert s.log_path == "/log" and s.log_url == PUBLIC + "/log"
    monkeypatch.delenv("HISTOR_LOG_ORIGIN")
    s = load_settings()  # the default origin: the public host + /log, as before
    assert s.checkpoint_origin == "histor.example.com/log" and s.log_path == "/log"
    assert s.witness_enabled is True and s.predecessor_base == ""


def test_issuer_and_tiles_of_a_successor_published_elsewhere(successor_env, world):
    services = world["services"]
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    with TestClient(create_app(services)) as client:
        issuer = client.get("/api/v1/issuer").json()
        assert issuer["checkpoint"]["origin"] == ORIGIN
        assert issuer["checkpoint"]["url"] == "https://logs.example.com/log/v2/checkpoint"
        assert issuer["checkpoint"]["tiles"]["prefix"] == "https://logs.example.com/log/v2/"
        # The checkpoint is served under the origin's path, which the public nginx of logs.example.com proxies.
        served = client.get("/log/v2/checkpoint")
        assert served.status_code == 200 and served.text.startswith(ORIGIN + "\n1\n")
        assert client.get("/log/checkpoint").status_code == 404
        # No witness here: its name and key stay with the original instance.
        assert issuer["witness"] is None
        assert client.post("/witness/v1/add-checkpoint", content=b"old 1\n").status_code == 404
    assert not services.settings.witness_key_path.exists()


def test_the_original_instance_describes_itself_as_before(world):
    with TestClient(create_app(world["services"])) as client:
        issuer = client.get("/api/v1/issuer").json()
        base = world["services"].settings.public_base
        assert issuer["checkpoint"]["url"] == f"{base}/checkpoint"
        assert issuer["checkpoint"]["tiles"]["prefix"] == f"{base}/log/"
        assert issuer["witness"] is not None


def test_a_server_points_to_its_earlier_history_once_the_predecessor_leaf_is_in(successor_env, world):
    world["mcp"].tools["/a"] = [tool("forecast", "Weather for a city.", city="string")]
    world["targets"].append(make_target("io.example/weather", "/a"))
    services = world["services"]
    services.crawler.run()
    tid = next(t["id"] for t in services.store.all_targets() if t["name"] == "io.example/weather")
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{tid}").json()["predecessor"] is None
        record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
        earlier = client.get(f"/api/v1/servers/{tid}").json()["predecessor"]
        assert earlier == {"origin": OLD, "record": f"{PUBLIC}/log/api/v1/servers/{tid}"}
        at = client.get(f"/api/v1/servers/{tid}", params={"at": "2026-12-01T00:00:00Z"}).json()
        assert at["predecessor"]["record"] == f"{PUBLIC}/log/api/v1/servers/{tid}?at=2026-12-01T00%3A00%3A00Z"


def test_no_predecessor_base_no_pointer(world):
    world["mcp"].tools["/a"] = [tool("forecast", "Weather for a city.", city="string")]
    world["targets"].append(make_target("io.example/weather", "/a"))
    services = world["services"]
    services.crawler.run()
    record(services, PREDECESSOR, verify_checkpoint(final_checkpoint(), [OLD_VKEY], WITNESS_VKEYS, min_cosigners=2))
    tid = next(t["id"] for t in services.store.all_targets() if t["name"] == "io.example/weather")
    with TestClient(create_app(services)) as client:
        assert client.get(f"/api/v1/servers/{tid}").json()["predecessor"] is None
