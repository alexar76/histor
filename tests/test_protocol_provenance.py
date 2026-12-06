"""Protocol changes stay visible even when both observations have the same tool definitions."""

from __future__ import annotations

import gzip
import json
from dataclasses import replace
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from histor import dataset
from histor.app import create_app
from histor.labels import CONTINUITY, OBSERVATION
from tests.conftest import make_target, tool
from tests.test_packages import FakePackages, package_target


def test_timeline_does_not_collapse_different_protocols(world, monkeypatch):
    services = world["services"]
    target = make_target("io.example/protocol", "/a")
    world["targets"].append(target)
    world["mcp"].tools["/a"] = [tool("read")]
    services.crawler.run()
    original = services.crawler.reader.list_tools
    monkeypatch.setattr(services.crawler.reader, "list_tools",
                        lambda url: replace(original(url), protocol_version="2026-07-28"))
    for _ in range(2):
        world["clock"].advance(days=1)
        services.crawler.run()
    with TestClient(create_app(services)) as client:
        timeline = client.get(f"/api/v1/servers/{target.id}").json()["timeline"]
    assert [row["protocolVersion"] for row in timeline] == ["2026-07-28", "2025-06-18"]
    assert [row["count"] for row in timeline] == [2, 1]
    assert timeline[0]["toolSetDigest"] == timeline[1]["toolSetDigest"]


def test_package_dataset_preserves_observed_protocol(world, tmp_path):
    class Packages(FakePackages):
        def observe(self, *args, **kwargs):
            return replace(super().observe(*args, **kwargs), protocol_version="2026-07-28")

    packages = Packages()
    target = package_target()
    packages.latest[target.endpoint] = "1.0.0"
    packages.tools[(target.endpoint, "1.0.0")] = [tool("read")]
    world["targets"].append(target)
    services = world["services"]
    services.crawler.packages = packages
    services.crawler.run()
    dataset.export(services.store, services.key, tmp_path / "export")
    with gzip.open(tmp_path / "export/package_observations.jsonl.gz", "rt") as stream:
        rows = [json.loads(line) for line in stream]
    assert rows[0]["protocolVersion"] == "2026-07-28"
    assert rows[0]["packageVersion"] == "1.0.0"


def test_timeline_around_a_past_moment(world):
    """`?at=` gives the reads around that moment, which the page of the newest reads stops reaching."""
    services = world["services"]
    target = make_target("io.example/older", "/a")
    world["targets"].append(target)
    for day in range(5):
        world["mcp"].tools["/a"] = [tool(f"read_{day}")]
        services.crawler.run()
        world["clock"].advance(days=1)
    with TestClient(create_app(services)) as client:
        newest = client.get(f"/api/v1/servers/{target.id}").json()["timeline"]
        assert len(newest) == 5
        second = newest[-2]  # the timeline is newest first
        page = client.get(f"/api/v1/servers/{target.id}", params={"at": second["from"]}).json()
        assert page["timelineAt"] == second["from"]
        assert set(page) == {"server", "timelineAt", "timeline", "labelsAt"}
        assert [r["toolSetDigest"] for r in page["timeline"]] == [r["toolSetDigest"] for r in newest]
        assert client.get(f"/api/v1/servers/{target.id}", params={"at": "2026-11-07 19:34"}).status_code == 422
        assert client.get(f"/api/v1/servers/{target.id}", params={"at": "yesterday"}).status_code == 422
        assert client.get("/api/v1/servers/0000000000000000", params={"at": second["from"]}).status_code == 404
    # One read on each side: the store returns the nearest ones, the moment's own read counting as "before".
    near = services.store.history_around(target.id, second["from"], each=1)
    assert [h["toolset"] for h in near] == [newest[-3]["toolSetDigest"], second["toolSetDigest"]]


def test_the_cross_check_knows_what_a_server_page_holds():
    """digest_xcheck decides from these two limits whether a page is a server's whole history."""
    import inspect

    from histor import app as app_module
    from histor import digest_xcheck
    from histor.store import Store

    assert inspect.signature(Store.history).parameters["limit"].default == digest_xcheck.PAGE_READS
    assert f'"timeline": list(reversed(runs))[:{digest_xcheck.PAGE_RUNS}]' in inspect.getsource(app_module)

def test_labels_at_a_past_moment(world):
    """`?at=` also names the tool-set labels that speak for that moment: the read at or before it, and the next one,
    however far back; the newest-50 list of the page stops reaching it."""
    services = world["services"]
    target = make_target("io.example/labelled", "/l")
    world["targets"].append(target)
    for day in range(4):
        world["mcp"].tools["/l"] = [tool(f"read_{day}")]
        services.crawler.run()
        world["clock"].advance(days=1)
    by_time: dict[str, list[str]] = {}
    for lbl in sorted(services.store.labels_for(target.id, limit=500), key=lambda r: r["leaf_index"]):
        if lbl["method"] in (OBSERVATION, CONTINUITY):
            by_time.setdefault(lbl["observed_at"], []).append(lbl["id"])
    times = sorted(by_time)
    assert len(times) >= 3, "every read that changed the set is labelled"

    def an_hour_after(stamp: str) -> str:
        return (datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    with TestClient(create_app(services)) as client:
        def at(moment: str) -> dict:
            return client.get(f"/api/v1/servers/{target.id}", params={"at": moment}).json()["labelsAt"]

        def ids(rows: list) -> list:
            return [lbl["id"] for lbl in rows]

        got = at(an_hour_after(times[1]))  # between the second read and the third
        assert ids(got["atOrBefore"]) == by_time[times[1]] and ids(got["after"]) == by_time[times[2]]
        assert {lbl["methodShort"] for lbl in got["atOrBefore"] + got["after"]} <= {"observation", "continuity"}
        assert ids(at(times[0])["atOrBefore"]) == by_time[times[0]]  # the moment of a read counts as at or before it
        early = at("2000-01-01T00:00:00Z")  # before the first read nothing speaks for the moment
        assert early["atOrBefore"] == [] and ids(early["after"]) == by_time[times[0]]
        assert at("2100-01-01T00:00:00Z")["after"] == []  # after the last read nothing follows
