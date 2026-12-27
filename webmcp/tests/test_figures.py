import json

import pytest

from weblog import figures
from weblog.book import Book, Refused, parse_readings
from weblog.pages import build
from weblog.read import walked

WALK = {"totals": {"walked": 1500, "tools": 60, "no-tools": 940, "samePlatformSkipped": 40, "refused": 500}, "listSize": 9000, "top": 10000,
        "updatedAt": "2026-12-27T10:00:00Z"}


def test_the_page_counts_the_days_reading_and_the_walk_it_carries(tmp_path, kit):
    book = Book.open(tmp_path / "book")
    a = [kit.tool("read", annotations={"readOnlyHint": True}), kit.tool("buy", annotations={"readOnlyHint": False, "destructiveHint": True}), kit.tool("odd", annotations="x")]
    book.take(kit.pack("2026-12-27", kit.row("a.example", a, date="2026-12-27"), kit.row("b.example", [kit.tool("read")], date="2026-12-27"),
                       kit.row("c.example", status="refused", date="2026-12-27"), walk=WALK))
    build(book, tmp_path / "out")
    ours = json.loads((tmp_path / "out/statistics.json").read_text())
    assert (ours["sitesRead"], ours["sitesWithTools"], ours["tools"], ours["medianToolsPerSite"]) == (3, 2, 4, 2)
    assert (ours["saysItOnlyReads"], ours["saysItCanAct"], ours["saysNeither"], ours["saysItCanDestroyData"]) == (1, 1, 2, 1)
    assert ours["popularSites"]["percent"] == 6.0 and ours["popularSites"]["opened"] == 1000
    page = (tmp_path / "out/statistics/index.html").read_text()
    assert "<strong>6.0 %</strong> (95 % interval 4.7 to 7.6)" in page and "At least 40 sites of the 60" in page
    assert "statistics/</loc>" in (tmp_path / "out/sitemap.xml").read_text()


def test_a_day_without_the_walk_shows_the_first_count(kit):
    ours = figures.count(parse_readings(kit.pack("2026-12-26", kit.row("a.example", [kit.tool()], date="2026-12-26"))))
    assert (ours["popularSites"]["percent"], ours["popularSites"]["percentLow"], ours["popularSites"]["percentHigh"]) == (5.9, 5.4, 6.4)


@pytest.mark.parametrize("walk", [None, [], {"totals": []}, {**WALK, "totals": {"tools": "<b>"}}, {**WALK, "listSize": -1}, {**WALK, "top": True},
                                  {**WALK, "updatedAt": "<script>"}, {"totals": {}}])
def test_a_malformed_walk_is_refused(kit, walk):
    with pytest.raises(Refused, match="bad walk"):
        parse_readings(kit.pack("2026-12-27", kit.row("a.example", [kit.tool()], date="2026-12-27"), walk=walk))


def test_the_reader_carries_the_walk_when_there_is_one(tmp_path):
    f = tmp_path / "walk.json"
    assert walked(f) == {}
    f.write_text(json.dumps({**WALK, "done": {"order": ["x"]}, "gamblingFound": ["secret.example"]}))
    assert walked(f) == {"walk": WALK}
    f.write_text("{")
    assert walked(f) == {}
