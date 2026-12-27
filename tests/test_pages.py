"""Pages rendered whole on the server (histor.pages): who declares their tool sets, one page per publisher
namespace, the week in numbers, and the structured data of a server page."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from histor import pages
from histor.app import create_app
from tests.conftest import make_target, tool

TOOLS = [tool("convert", "Convert a value between units."), tool("list_units", "List the units.")]


def _statement(state: str, contract: str | None, version: str = "1.4.0") -> str:
    return json.dumps({"state": state, "checkedAt": "2026-11-24T12:00:00Z", "inForce": {
        "format": "addon-declaration/0.2", "version": version, "issuedAt": "2026-11-24T09:00:00Z",
        "key": {"method": "http", "domain": "units.example", "alg": "ed25519"},
        "toolSetDigest": {"contract": contract, "extras": "sha256-x"}}})


@pytest.fixture
def site(world):
    """Three publishers in week 2026-W48: one signs and agrees, one signs something else, one declares unsigned."""
    world["clock"].advance(days=84, hours=10)          # 2026-11-24, a Tuesday
    served = {"/units": TOOLS, "/rates": TOOLS, "/other": [tool("drop", "Drop it.")], "/plain": TOOLS, "/solo": TOOLS,
              "/sneaky": TOOLS}
    world["mcp"].tools.update(served)
    targets = {
        "units": make_target("io.example/units", "/units"), "rates": make_target("io.example/rates", "/rates"),
        "other": make_target("com.other/thing", "/other"), "plain": make_target("dev.plain/a_b", "/plain"),
        "solo": make_target("org.solo/one", "/solo"),
        # A name that only a LIKE wildcard would match: "dev.plain" must not take "devXplain/…".
        "sneaky": make_target("devXplain/sneaky", "/sneaky"),
    }
    world["targets"] += list(targets.values())
    s = world["services"]
    s.crawler.run()
    world["clock"].advance(hours=2)
    world["mcp"].tools["/rates"] = [*TOOLS, tool("rates", "Exchange rates.")]      # one change, no version moving
    s.crawler.run()
    digest = {name: s.store.target(t.id)["current_toolset"] for name, t in targets.items()}
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        for name, contract, state in (("units", digest["units"], "verified"), ("other", "sha256-not-what-is-served", "verified"),
                                      ("rates", digest["rates"], "signature_invalid")):
            tx.execute("INSERT INTO declaration_urls(target_id, url, first_seen, last_fetched, last_ok, pointer, statement) "
                       "VALUES(?, ?, ?, ?, ?, ?, ?)",
                       (targets[name].id, f"https://{name}.example/.well-known/addon-declaration/x.json", now, now, now,
                        json.dumps({"hash": "sha256:" + "1" * 64}), _statement(state, contract)))
        for name, toolset, source in (("units", digest["units"], "signed"), ("plain", digest["plain"], "registry"),
                                      ("solo", "sha256-older-set", "registry")):
            tx.execute("INSERT INTO declared_toolsets(target_id, toolset, tool_count, first_declared, last_declared, source) "
                       "VALUES(?, ?, 2, ?, ?, ?)", (targets[name].id, toolset, now, now, source))
    with TestClient(create_app(s)) as client:
        yield client, world, targets, digest


def _view(html: str) -> str:
    return html[html.index('<div id="view"'):]


def test_the_declared_page_names_who_signed_and_whether_it_agrees_with_the_reading(site):
    client, _world, targets, digest = site
    r = client.get("/declared")
    assert r.status_code == 200 and "max-age=300" in r.headers["cache-control"]
    view = _view(r.text)
    assert "Signed statements that verify: 2 servers of 2 publishers" in view
    assert "For 1 of them the signed contract digest is the tool set HISTOR reads now" in view
    assert f'<a href="/s/{targets["units"].id}">' in view and "agrees with the tool set HISTOR reads" in view
    assert "differs from the tool set HISTOR reads" in view
    # A statement whose check failed is not listed as verified, whatever it declares.
    assert f'/s/{targets["rates"].id}' not in view
    assert "Declared without a signature: 2 servers of 2 publishers" in view
    assert "For 1 of these servers a declared set is the one HISTOR reads now" in view
    assert '<a href="/p/dev.plain">dev.plain</a>' in view
    assert "<title>Publishers who declare their MCP tool sets · HISTOR</title>" in r.text
    assert '<link rel="canonical" href="http://127.0.0.1:9490/declared"/>' in r.text
    assert "does not say a server is safe" in view
    assert "HISTOR's own operator" not in view and "published by HISTOR" not in view

    doc = client.get("/api/v1/declared").json()
    assert doc["type"] == "histor.declared-index/v1"
    assert {(row["name"], row["agrees"]) for row in doc["signed"]} == {("io.example/units", True), ("com.other/thing", False)}
    assert next(r for r in doc["signed"] if r["agrees"])["observedToolSetDigest"] == digest["units"]
    assert {(row["name"], row["agrees"]) for row in doc["unsigned"]} == {("dev.plain/a_b", True), ("org.solo/one", False)}


def test_the_operators_own_servers_are_marked_among_the_signed(site):
    """HISTOR's operator signs declarations for its own servers too: the page says which ones are its own."""
    client, world, targets, digest = site
    own = make_target("dev.modelmarket/weather", "/own")
    world["mcp"].tools["/own"] = TOOLS
    s = world["services"]
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        tx.execute("INSERT INTO targets(id, name, endpoint, transport, registry, first_listed, last_listed, current_toolset, current_count) "
                   "VALUES(?, ?, ?, 'streamable-http', 'official', ?, ?, ?, 2)", (own.id, own.name, own.endpoint, now, now, digest["units"]))
        tx.execute("INSERT INTO declaration_urls(target_id, url, first_seen, last_fetched, last_ok, pointer, statement) VALUES(?, ?, ?, ?, ?, ?, ?)",
                   (own.id, "https://modelmarket.dev/.well-known/addon-declaration/x.json", now, now, now,
                    json.dumps({"hash": "sha256:" + "2" * 64}), _statement("verified", digest["units"])))
    r = client.get("/declared")
    view = _view(r.text)
    assert "Signed statements that verify: 3 servers of 3 publishers" in view
    assert "1 of the 3 are servers of HISTOR's own operator and are marked." in view
    assert "1 server · key at units.example · published by HISTOR's operator" in view
    assert "(2 of them not HISTOR&#x27;s own)" in r.text or "(2 of them not HISTOR's own)" in r.text


def test_a_publisher_page_lists_its_servers_and_nothing_of_another_namespace(site):
    client, _world, targets, _digest = site
    r = client.get("/p/io.example")
    view = _view(r.text)
    assert r.status_code == 200 and "MCP servers published as io.example" in view
    assert "2 entries of the official MCP registry under this name are listed" in view
    assert "1 changed them at least once" in view
    assert f'/s/{targets["units"].id}' in view and "signed declaration verifies" in view
    assert f'/s/{targets["rates"].id}' in view and "3 tools" in view and "1 change," in view
    assert targets["plain"].id not in view
    plain = _view(client.get("/p/dev.plain").text)
    assert "sneaky" not in plain and "declares its tool set" in plain and "1 entry of the official MCP registry" in plain
    assert client.get("/p/nobody.here").status_code == 404
    assert client.get("/p/bad%20name").status_code == 404
    assert client.head("/p/io.example").status_code == 200


def test_a_finished_week_is_counted_once_and_served_as_page_json_and_feed(site):
    client, world, targets, _digest = site
    doc = client.get("/api/v1/weekly/2026-W48").json()
    assert (doc["week"], doc["complete"], doc["from"], doc["until"]) == ("2026-W48", True, "2026-11-23T00:00:00Z", "2026-11-30T00:00:00Z")
    assert (doc["changes"], doc["serversChanged"], doc["serversChangedWithoutVersionChange"]) == (1, 1, 1)
    assert doc["firstListed"] == 6 and doc["firstRead"] == 6
    assert doc["mostChanged"] == [{"id": targets["rates"].id, "changes": 1, "name": "io.example/rates", "title": "rates"}]
    assert "securityEvents" not in doc   # counting them takes nine seconds a week on the production log
    # Counted once: what happens later in the database does not move a finished week.
    with world["services"].store.db.transaction() as tx:
        tx.execute("DELETE FROM changes")
    assert client.get("/api/v1/weekly/2026-W48").json()["changes"] == 1
    assert world["services"].store.get_meta("weekly.numbers/2:2026-W48")

    r = client.get("/weekly/2026-W48")
    view = _view(r.text)
    assert r.status_code == 200 and "MCP tool definitions, week 2026-W48" in view and "2026-11-23 to 2026-11-29, UTC" in view
    assert "this week is not over" not in view
    assert f'<a href="/s/{targets["rates"].id}">rates</a>' in view
    assert '<a href="/weekly/2026-W47">2026-W47</a>' in view and 'Next: <a href="/weekly/2026-W49">' in view
    assert "<title>MCP tool definitions, week 2026-W48: 1 servers changed · HISTOR</title>" in r.text

    feed = client.get("/weekly/feed.xml")
    assert feed.status_code == 200 and feed.headers["content-type"].startswith("application/atom+xml")
    assert "<id>http://127.0.0.1:9490/weekly/" in feed.text and feed.text.count("<entry>") >= 1
    latest = client.get("/weekly")
    slug = pages.last_complete_week(datetime.now(UTC))
    assert latest.status_code == 200 and f'<link rel="canonical" href="http://127.0.0.1:9490/weekly/{slug}"/>' in latest.text


def test_weeks_that_do_not_exist_are_404(site):
    client = site[0]
    for slug in ("2026-W38", "2026-W54", "2026-W1", "nonsense", "2099-W01"):
        assert client.get(f"/weekly/{slug}").status_code == 404, slug
        assert client.get(f"/api/v1/weekly/{slug}").status_code == 404, slug


def test_the_sitemap_names_the_new_pages_and_only_publishers_with_more_than_one_server(site):
    client = site[0]
    assert "/sitemap-publishers.xml</loc>" in client.get("/sitemap.xml").text
    site_map = client.get("/sitemap-site.xml").text
    assert "/declared</loc>" in site_map and "/weekly</loc>" in site_map and "/weekly/2026-W48</loc>" in site_map
    publishers = client.get("/sitemap-publishers.xml").text
    assert "/p/io.example</loc>" in publishers and "/p/org.solo</loc>" not in publishers


def test_a_server_page_carries_its_own_structured_data_and_links_to_its_publisher(site):
    client, _world, targets, _digest = site
    html = client.get(f"/s/{targets['units'].id}").text
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S)
    doc = json.loads(blocks[-1])
    assert doc["@type"] == "WebPage" and doc["url"].endswith(f"/s/{targets['units'].id}")
    assert doc["about"]["identifier"] == "io.example/units" and doc["about"]["@type"] == "SoftwareApplication"
    assert [i["name"] for i in doc["breadcrumb"]["itemListElement"]] == ["Servers", "io.example", "units"]
    assert doc["breadcrumb"]["itemListElement"][1]["item"].endswith("/p/io.example")
    assert '<a href="/p/io.example">io.example</a>' in _view(html)


def test_structured_data_cannot_close_its_script_element():
    block = pages.server_jsonld({"id": "a" * 16, "name": "io.x/</script><script>alert(1)</script>", "title": "T & <b>",
                                 "description": "d", "version": "1", "endpoint": "https://x.example/mcp", "last_ok": None},
                                "https://histor.example")
    assert "<" not in block and ">" not in block and "&" not in block
    assert json.loads(block)["about"]["name"] == "T & <b>"


def test_week_arithmetic():
    assert pages.week_bounds("2026-W48") == ("2026-11-23T00:00:00Z", "2026-11-30T00:00:00Z")
    assert pages.week_bounds("2026-W53") == ("2026-12-28T00:00:00Z", "2027-01-04T00:00:00Z")
    assert pages.week_bounds("2025-W53") is None and pages.week_bounds("2026-W00") is None
    assert pages.week_slug(date(2027, 1, 3)) == "2026-W53" and pages.week_slug(date(2027, 1, 4)) == "2027-W01"
    assert pages.last_complete_week(datetime(2026, 12, 3, 12, tzinfo=UTC)) == "2026-W48"
    assert pages.last_complete_week(datetime(2026, 11, 30, 0, 0, tzinfo=UTC)) == "2026-W48"
    assert pages.previous_weeks("2027-W01", 3) == ["2027-W01", "2026-W53", "2026-W52"]


def test_publisher_namespaces_skip_single_servers_and_odd_names():
    names = ["io.a/x", "io.a/y", "io.b/z", "no-namespace", "bad name/x", "bad name/y", "io.c/1", "io.c/2", "io.c/3"]
    assert pages.publisher_namespaces(names) == [("io.c", 3), ("io.a", 2)]


def test_a_differing_statement_with_an_older_read_is_re_read_first_and_says_so(site):
    """2026-12-13: our doors showed as differing for half a day on two-day-old reads while they agreed. A difference
    stands only once a read made after the statement's check confirms it; until then the door is queued first."""
    client, world, targets, digest = site
    s = world["services"]
    other, units = targets["other"].id, targets["units"].id
    with s.store.db.transaction() as tx:
        tx.execute("UPDATE targets SET last_ok=? WHERE id=?", ("2026-11-20T00:00:00Z", other))
        for tid in (other, units):
            tx.execute("INSERT INTO remote_schedule(target_id, host, next_due) VALUES(?, 'h.example', ?) "
                       "ON CONFLICT(target_id) DO UPDATE SET next_due=excluded.next_due", (tid, "2026-12-31T00:00:00Z"))
    now = world["clock"]()
    assert s.crawler.recheck_differing_doors() == 1
    with s.store.db.read() as tx:
        due = {r["target_id"]: r["next_due"] for r in tx.execute("SELECT target_id, next_due FROM remote_schedule")}
    assert due[other] == now and due[units] == "2026-12-31T00:00:00Z"   # the agreeing one keeps its turn
    assert s.crawler.recheck_differing_doors() == 0                     # already at the front: nothing more to do
    row = next(r for r in pages.verified_rows(s.store.signed_declarations()) if r["id"] == other)
    assert row["readBeforeStatement"] and row["observedAt"] == "2026-11-20T00:00:00Z"
    doc = pages.declared_json(s.store.signed_declarations(), s.store.registry_declarations(), now)
    signed = {r["name"]: r for r in doc["signed"]}
    assert signed["com.other/thing"]["readBeforeStatement"] is True and signed["com.other/thing"]["agrees"] is False
    assert signed["io.example/units"]["readBeforeStatement"] is False and signed["io.example/units"]["observedAt"]
    view = pages.declared_page(s.store.signed_declarations(), s.store.registry_declarations(), now).html
    assert "HISTOR's reading predates this statement; a new reading is queued (read" in view
    # A read made after the check that still differs is a difference, and stays where the schedule put it.
    with s.store.db.transaction() as tx:
        tx.execute("UPDATE targets SET last_ok=? WHERE id=?", ("2026-11-24T13:00:00Z", other))
        tx.execute("UPDATE remote_schedule SET next_due=? WHERE target_id=?", ("2026-12-31T00:00:00Z", other))
    assert s.crawler.recheck_differing_doors() == 0
    view = pages.declared_page(s.store.signed_declarations(), s.store.registry_declarations(), now).html
    assert "differs from the tool set HISTOR reads (read" in view


def _listed(tx, tid: str, name: str, endpoint: str, title: str, description: str, now: str, toolset: str | None) -> None:
    tx.execute("INSERT INTO targets(id, name, endpoint, transport, registry, title, description, first_listed, last_listed, "
               "current_toolset, current_count, last_status, last_ok, first_pinned, unchanged_since) "
               "VALUES(?, ?, ?, 'streamable-http', 'official', ?, ?, ?, ?, ?, 3, 'ok', ?, ?, ?)",
               (tid, name, endpoint, title, description, now, now, toolset, now, now, now))


def test_the_chinese_page_and_desk_put_servers_for_chinese_readers_first(site):
    """Baidu sends Chinese readers: /zh lists the servers written in Chinese or hosted under .cn, and the Chinese desk
    lists them before the rest. Japanese (kana) and a .cn that is not the host stay out."""
    client, world, _targets, digest = site
    now = world["clock"]()
    with world["services"].store.db.transaction() as tx:
        _listed(tx, "a" * 16, "cn.example/docs", "https://mcp.example.cn/mcp", "石墨文档", "在线文档协作", now, digest["units"])
        _listed(tx, "b" * 16, "io.github.x/rates", "https://rates.example.com/mcp", "Rates", "汇率 exchange rates", now, None)
        _listed(tx, "c" * 16, "io.github.x/jp", "https://jp.example.com/mcp", "日本語", "カタカナの説明 漢字", now, digest["units"])
        _listed(tx, "d" * 16, "io.github.x/path", "https://x.example.com/a.cn/mcp", "Path", "English", now, digest["units"])
        _listed(tx, "e" * 16, "io.github.x/host", "https://api.example.com.cn:8443/mcp", "Host", "English", now, digest["units"])
    r = client.get("/zh")
    view = _view(r.text)
    assert r.status_code == 200 and '<html lang="zh-Hans">' in r.text
    assert "面向中文用户的 MCP 服务器" in view and "有 3 个面向中文用户" in view
    assert f'/s/{"a" * 16}?lang=zh' in view and f'/s/{"b" * 16}?lang=zh' in view and f'/s/{"e" * 16}?lang=zh' in view
    assert "c" * 16 not in view and "d" * 16 not in view
    # Read servers first: the one with no tool set on record comes last.
    assert view.index("e" * 16) < view.index("b" * 16) and view.index("a" * 16) < view.index("b" * 16)
    assert "暂无工具集记录" in view and "/zh</loc>" in client.get("/sitemap-site.xml").text
    assert client.head("/zh").status_code == 200

    first = [s["id"] for s in client.get("/api/v1/servers?audience=zh&limit=3").json()["servers"]]
    assert set(first) == {"a" * 16, "b" * 16, "e" * 16}
    plain = [s["id"] for s in client.get("/api/v1/servers?limit=3").json()["servers"]]
    assert set(plain) != set(first)
    assert client.get("/api/v1/servers?audience=ja").status_code == 422


def test_the_audience_rule_reads_text_and_the_host_only():
    from histor import audience
    assert audience.matches("石墨文档 MCP", None, "https://x.example/mcp")
    assert audience.matches("Drugnews 藥時事", "Taiwan biotech", "https://x.example/mcp")   # traditional characters
    assert not audience.matches("日本語の説明", "", "https://x.example/mcp")
    assert audience.matches("", "", "https://user@api.example.cn/mcp") and audience.matches("", "", "http://a.cn")
    assert not audience.matches("", "", "https://example.com/a.cn") and not audience.matches("", "", "https://a.cn.example.com/")
    assert not audience.matches(None, None, None)


def _entry(name, endpoint, status="ok", *, transport="streamable-http", tools=5, steady=1, recent=0, ever=0):
    return {"name": name, "endpoint": endpoint, "transport": transport, "last_status": status, "current_count": tools,
            "steady": steady, "recent": recent, "ever": ever}


def test_the_survey_keeps_remote_and_packages_apart_and_names_the_large_hosts():
    rows = [_entry(f"io.big/{i}", f"https://big.example/{i}", recent=1, ever=1) for i in range(1001)]
    rows += [_entry("io.a/x", "https://a.example/mcp", tools=3, recent=1, ever=1), _entry("io.a/x", "https://a.example/sse", tools=9),
             _entry("io.b/x", "https://b.example/mcp", "http-401", steady=0), _entry("io.c/x", "https://c.example/mcp", "robots-disallowed", steady=0),
             _entry("io.d/x", "https://d.example/mcp", "dns", steady=0), _entry("io.e/x", "https://e.example/mcp", None, steady=0),
             _entry("io.p/x", "npm:x", transport="stdio", tools=11, ever=1)]
    s = pages.survey(rows, "2026-12-23T12:00:00Z")
    assert s["registry"] == {"servers": 1007, "entries": 1008}
    assert s["remote"]["largeHosts"] == [{"host": "big.example", "endpoints": 1001}]
    assert s["remote"]["entries"] == 6 and s["remote"]["medianTools"] == 3
    assert s["remote"]["lastReading"] == {"answered": 2, "wantsCredentials": 1, "closedToCrawlers": 1, "failed": 1, "notTried": 1}
    assert s["remote"]["readForAMonth"] == {"servers": 2, "changedInLast30Days": 1, "changedSinceFirstReading": 1}
    assert s["packages"]["readForAMonth"] == {"servers": 1, "changedInLast30Days": 0, "changedSinceFirstReading": 1}
    page = pages.statistics_page(s, [])
    assert page.title.startswith("MCP server statistics, December 2026")
    assert "2 of 5 (40%) returned their tool list" in page.html and "50% of remote servers in the last 30 days: 1 of the 2" in page.html
    # Nothing read yet: a page without shares, not a division by zero.
    assert "—" in pages.statistics_page(pages.survey([], "2026-12-23T12:00:00Z"), []).html


def test_the_statistics_page_is_served_whole_with_its_json_and_is_in_the_sitemap(site):
    client = site[0]
    doc = client.get("/api/v1/mcp-statistics").json()
    assert doc["type"] == "histor.mcp-statistics/v1" and doc["registry"]["servers"] >= 6
    assert client.get("/api/v1/weekly/2026-W48").status_code == 200
    r = client.get("/mcp-statistics")
    assert r.status_code == 200 and "<title>MCP server statistics, " in r.text
    view = _view(r.text)
    assert "How many remote MCP servers answer?" in view and '<table class="stats">' in view and '<th scope="row">' in view
    assert '<link rel="canonical" href="http://127.0.0.1:9490/mcp-statistics"/>' in r.text
    data = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text, flags=re.S)[-1])
    assert data["@type"] == "Dataset" and data["dateModified"] == doc["generatedAt"]
    assert "/mcp-statistics</loc>" in client.get("/sitemap-site.xml").text


# ── numbers that were not what the page said they were (audit of 2026-12-25) ──────────────────


def _at(monkeypatch, stamp: str) -> None:
    """Make the app's wall clock read `stamp` (the crawler's clock is the world's own)."""
    from datetime import UTC, datetime

    import histor.app as app_module

    frozen = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)

    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen if tz else frozen.replace(tzinfo=None)

    monkeypatch.setattr(app_module, "datetime", _Clock)


def test_a_week_read_while_it_ran_is_counted_again_once_it_is_over(site, monkeypatch):
    """The unfinished and the finished week shared one cache entry, and the age test used the
    asker's TTL: read on Sunday afternoon, the partial numbers were served after midnight as
    the finished week for up to 24 hours, and nothing was kept."""
    client, world, _targets, _digest = site
    store = world["services"].store
    _at(monkeypatch, "2026-11-29T14:00:00Z")                      # Sunday of 2026-W48
    running = client.get("/api/v1/weekly/2026-W48").json()
    assert running["complete"] is False
    assert store.get_meta("weekly.numbers/2:2026-W48") is None
    # More happens before the week ends: here, the records of the week change under the cache.
    with store.db.transaction() as tx:
        tx.execute("DELETE FROM changes")
    _at(monkeypatch, "2026-11-30T00:05:00Z")                      # Monday, five minutes into W49
    finished = client.get("/api/v1/weekly/2026-W48").json()
    assert finished["complete"] is True
    assert finished["changes"] == 0, "the numbers cached while the week ran were served as final"
    assert running["changes"] == 1
    kept = store.get_meta("weekly.numbers/2:2026-W48")
    assert kept and json.loads(kept)["changes"] == 0


def test_the_registry_figures_do_not_count_histors_own_list():
    """On 2026-12-25 the page said the official registry lists 134,587 servers in 145,558
    entries; 30,471 of those entries were HISTOR's own list of servers the registry does not
    carry, and 30,424 of the 67,004 "registry packages" were from it."""
    from histor.subject import REGISTRY_CURATED, REGISTRY_OFFICIAL

    def entry(name, endpoint, registry, **kw):
        return {**_entry(name, endpoint, **kw), "registry": registry}

    rows = [entry("io.a/x", "https://a.example/mcp", REGISTRY_OFFICIAL, tools=3, recent=1, ever=1),
            entry("io.a/x", "npm:a-x", REGISTRY_OFFICIAL, transport="stdio", tools=7),
            entry("io.b/y", "npm:b-y", REGISTRY_OFFICIAL, transport="stdio", tools=9, ever=1)]
    rows += [entry(f"histor/pkg-{i}", f"npm:pkg-{i}", REGISTRY_CURATED, transport="stdio", tools=40, recent=1, ever=1)
             for i in range(20)]
    rows += [entry("histor/remote-1", "https://elsewhere.example/mcp", REGISTRY_CURATED, tools=50)]
    s = pages.survey(rows, "2026-12-25T12:00:00Z")
    assert s["registry"] == {"servers": 2, "entries": 3}
    assert s["remote"]["entries"] == 1 and s["remote"]["medianTools"] == 3
    assert s["packages"]["entries"] == 2 and s["packages"]["medianTools"] == 7
    assert s["packages"]["readForAMonth"] == {"servers": 2, "changedInLast30Days": 0, "changedSinceFirstReading": 1}
    outside = s["outsideRegistry"]
    assert (outside["entries"], outside["packageEntries"], outside["remoteEntries"]) == (21, 20, 1)
    assert outside["readForAMonth"]["changedInLast30Days"] == 20
    page = pages.statistics_page(s, [])
    assert "The official MCP registry lists 2 servers." in page.html
    assert "2 server names in the official registry, with 3 entries" in page.html
    assert "HISTOR also reads 21 entries from its own list of servers the registry does not carry" in page.html
    assert "(20 npm and PyPI packages, 1 remote endpoints)" in page.html
    assert "none of them is in a figure on this page" in page.html
    assert page.description.startswith("2 MCP servers in the official registry.")
    # A log with nothing of its own list says nothing about one.
    only = pages.survey(rows[:3], "2026-12-25T12:00:00Z")
    assert only["outsideRegistry"]["entries"] == 0
    assert "its own list" not in pages.statistics_page(only, []).html


def test_the_store_says_which_registry_an_entry_is_from(site):
    _client, world, _targets, _digest = site
    rows = world["services"].store.survey_rows("2026-11-01T00:00:00Z", "2026-11-01T00:00:00Z", "2026-11-01T00:00:00Z")
    assert rows and all("registry" in dict(r) for r in rows)
