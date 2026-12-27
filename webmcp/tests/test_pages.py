import json
import re
from html.parser import HTMLParser

from weblog.book import Book
from weblog.discover import gambling, walk
from weblog.pages import build, compare, summary
from weblog.read import load_sites, same_site

EVIL = '<script>alert(1)</script><img src=x onerror=alert(1)>" onmouseover="x'


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.seen, self.open = [], []

    def handle_starttag(self, tag, attrs):
        self.seen.append((tag, dict(attrs)))
        if tag not in ("meta", "link", "input", "br", "img"):
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.seen.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        assert self.open.pop() == tag


def make(tmp_path, kit):
    book = Book.open(tmp_path / "book")
    old = [kit.tool("buy", "Buy one item."), kit.tool("old", EVIL)]
    new = [kit.tool("buy", "Buy one item at once.", annotations={"readOnlyHint": False}), kit.tool(EVIL, EVIL, inputSchema={"properties": {EVIL: {"description": EVIL}}})]
    book.take(kit.pack("2026-12-25", kit.row("a.example", old), kit.row("b.example", [kit.tool()])))
    book.take(kit.pack("2026-12-26", kit.row("a.example", new, date="2026-12-26"), kit.row("b.example", status="refused", date="2026-12-26")))
    out = tmp_path / "out"
    return book, out, build(book, out)


def test_pages_are_well_formed_and_nothing_a_site_wrote_becomes_markup(tmp_path, kit):
    _, out, counts = make(tmp_path, kit)
    assert counts == {"sites": 2, "changes": 1, "treeSize": 5}
    pages = list(out.rglob("*.html"))
    assert len(pages) == 7
    for page in pages:
        tags = Tags()
        tags.feed(page.read_text())
        assert not tags.open, page
        assert [a.get("src") for t, a in tags.seen if t == "script"] == ["/web/static/web.js"]
        assert not any(t == "img" or k.startswith("on") for t, a in tags.seen for k in a)
    text = (out / "s/a.example/index.html").read_text()
    assert "1 new tool, 1 tool removed, 1 description rewritten, 1 behaviour mark changed" in text
    assert re.search(r"<ins>[^<]*once", text) and "says it can act" in text
    assert "the site refused our reader" in (out / "s/b.example/index.html").read_text()


def test_every_internal_link_leads_somewhere(tmp_path, kit):
    book, out, _ = make(tmp_path, kit)
    for page in out.rglob("*.html"):
        for link in re.findall(r'(?:href|src)="(/web/[^"#]*)', page.read_text()):
            # readings/ and sets/ are served from the book
            path = (book.root if link.startswith("/web/readings/") else out) / link.removeprefix("/web/")
            assert path.is_file() or (path / "index.html").is_file(), (page, link)
    record = json.loads((out / "api/a.example.json").read_text())
    assert [h["entry"] for h in record["history"]] == [0, 3]
    assert (tmp_path / "book/sets" / record["history"][1]["toolSetFile"].rsplit("/", 1)[1]).is_file()
    assert json.loads((out / "names.json").read_text()) == ["a.example", "b.example"]
    assert "a.example" in (out / "feed.xml").read_text()


def test_summary_names_each_kind(kit):
    a = [kit.tool("x", inputSchema={"type": "object"}), kit.tool("y")]
    assert summary(compare(a, [kit.tool("x", inputSchema={"type": "array"}), kit.tool("y", title="Y")])) == "1 parameter list changed, 1 title or frame changed"
    assert summary(compare(a, a[:1])) == "1 tool removed"


def test_lists(tmp_path):
    import gzip
    f = tmp_path / "s.txt"
    f.write_text("# note\na.example https://a.example/\nA.example https://other.example/\nb.example http://b.example/\nbroken\n")
    assert load_sites(f, tmp_path / "missing") == [{"site": "a.example", "url": "https://a.example/"}]
    packed = gzip.compress(b"origin,rank\nhttps://a.example,1000\nhttp://b.example,1000\nhttps://pornsite.example,1000\nhttps://c.example,1000000\n")
    assert walk(packed, 100_000) == (["https://a.example"], {"adult": 1, "gambling": 0})


def test_same_site():
    assert same_site("www.a.example", "shop.a.example") and same_site("a.example", "www.a.example")
    assert not same_site("a.example", "consent.other.example")
    assert not same_site("yahoo.com", "guce.example.com")


def test_gambling_sites_are_left_out_and_their_neighbours_are_not():
    for name in ("mytogel158.com", "sritotogemini.com", "27beton138.net", "02.aksesbandar126.com", "rajalotre-go.com",
                 "admin.celuapuestas.bond", "www.sportsbetting.ag", "sportsbook.fanduel.com", "1xlite-83442.com", "melbet.com", "dewawinbetsitus.online"):
        assert gambling(name, [], []), name
    for name in ("alphabet.com", "tibet.net", "beta.example.com", "betterment.com", "www.poderjudicial.es", "italotreno.com",
                 "app.laposta.nl", "dostavka.yandex.ru", "kotabandarlampung.epuskesmas.id", "rottentomatoes.com",
                 "www.unlockffbeta.com", "www.bettwaren-shop.de", "sweatybetty.com", "windows.example", "totowa.example", "bethlehem.example"):
        assert not gambling(name, ["Welcome", "One lottery mentioned once"], []), name
    assert gambling("moon-10.com", ["MOON: Situs Toto Slot Resmi"], [])
    assert gambling("moon-10.com", ["Moon", "casino and slots"], [])
    assert gambling("moon-10.com", ["Moon"], [{"name": "find_casino", "description": "Search every poker room"}])
    assert not gambling("shop.example", ["Shop", "Watches"], [{"name": "search_time_slots", "description": "Free hours"}])
    chat = [{"name": "text_ask_business", "description": "Ask"}, {"name": "text_fill_prechat", "description": "Fill"}]
    assert gambling("wis77agent.com", ["Famous Indo Business"], chat) and not gambling("shop.example", ["Shop"], chat)
    assert not gambling("shop24.example", ["Shop"], [*chat, {"name": "search_catalog", "description": "Search"}])
