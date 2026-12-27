import base64
import hashlib
import json

import pytest
from weblog import ORIGIN
from weblog.book import DAY, NONE, TOOLS, Book, Refused, parse_readings
from weblog.toolset import BadToolSet, canonical, digest

from histor import merkle
from histor.checkpoint import VerifierKey, parse_checkpoint_text, parse_note, verify_log_signature
from histor.keys import KeyMismatch


def kinds(book):
    return [(e["type"], e.get("site")) for e in book.entries]


def test_first_reading_change_and_quiet_day(tmp_path, kit):
    a, b = [kit.tool()], [kit.tool(description="Search, then buy.")]
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-25", kit.row("a.example", a)))
    book.take(kit.pack("2026-12-26", kit.row("a.example", a, date="2026-12-26", again=False)))
    day = book.take(kit.pack("2026-12-27", kit.row("a.example", b, date="2026-12-27")))
    assert kinds(book) == [(TOOLS, "a.example"), (DAY, None), (DAY, None), (TOOLS, "a.example"), (DAY, None)]
    assert book.entries[3]["previous"] == 0 and day["changed"] == 1
    assert Book.open(tmp_path).leaves == book.leaves
    assert book.tool_set(digest(a))[0]["description"] == "Search the shop."


def test_a_difference_seen_once_is_not_a_change(tmp_path, kit):
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-25", kit.row("a.example", [kit.tool()])))
    other = [kit.tool("other")]
    for date, again in (("2026-12-26", False), ("2026-12-27", digest([kit.tool("third")]))):
        assert book.take(kit.pack(date, kit.row("a.example", other, date=date, again=again)))["unsteady"] == 1
    assert [e["type"] for e in book.entries].count(TOOLS) == 1


def test_gone_needs_three_empty_days_and_a_refusal_does_not_count(tmp_path, kit):
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-25", kit.row("a.example", [kit.tool()])))
    for date, status in (("2026-12-26", "no-tools"), ("2026-12-27", "refused"), ("2026-12-28", "no-tools")):
        book.take(kit.pack(date, kit.row("a.example", date=date, status=status)))
        assert not any(e["type"] == NONE for e in book.entries)
    assert book.take(kit.pack("2026-12-29", kit.row("a.example", date="2026-12-29")))["gone"] == 1
    assert book.take(kit.pack("2026-12-30", kit.row("a.example", date="2026-12-30")))["gone"] == 0
    book.take(kit.pack("2026-12-31", kit.row("a.example", [kit.tool()], date="2026-12-31")))
    assert [e["type"] for e in book.entries if e["type"] != DAY] == [TOOLS, NONE, TOOLS]


def test_a_day_with_tools_starts_the_empty_count_again(tmp_path, kit):
    book, t = Book.open(tmp_path), [kit.tool()]
    for date, tools in (("2026-12-25", t), ("2026-12-26", None), ("2026-12-27", None), ("2026-12-28", t), ("2026-12-29", None), ("2026-12-30", None)):
        book.take(kit.pack(date, kit.row("a.example", tools, date=date)))
    assert not any(e["type"] == NONE for e in book.entries)


def test_a_reader_that_lost_its_sight_is_refused(tmp_path, kit):
    book, t = Book.open(tmp_path), [kit.tool()]
    book.take(kit.pack("2026-12-25", *(kit.row(f"s{i}.example", t) for i in range(100))))
    blind = lambda n: [kit.row(f"s{i}.example", None if i < n else t, date="2026-12-26") for i in range(100)]  # noqa: E731
    with pytest.raises(Refused, match="16 of 100"):
        book.take(kit.pack("2026-12-26", *blind(16)))
    assert len(book.days()) == 1 and not (tmp_path / "readings/2026-12-26.json.gz").exists()
    assert book.take(kit.pack("2026-12-26", *blind(9)))["gone"] == 0


def test_a_day_is_taken_once_and_in_order(tmp_path, kit):
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-26", kit.row("a.example", [kit.tool()])))
    before = (tmp_path / "entries.jsonl").read_bytes()
    for date in ("2026-12-26", "2026-12-25"):
        with pytest.raises(Refused):
            book.take(kit.pack(date, kit.row("b.example", [kit.tool()])))
    assert (tmp_path / "entries.jsonl").read_bytes() == before


@pytest.mark.parametrize("bad", [
    {"site": "../key"}, {"site": "a..b"}, {"site": "A.example"}, {"site": "a/b"}, {"site": ""}, {"site": None},
    {"url": "http://a.example/"}, {"url": "javascript:alert(1)"}, {"at": "yesterday"}, {"toolSet": "sha256-AAAA"},
    {"tools": []}, {"tools": [{"description": "no name"}]}, {"again": {"at": "x"}}, {"again": "yes"}])
def test_hostile_rows_are_refused(tmp_path, kit, bad):
    book = Book.open(tmp_path)
    with pytest.raises((Refused, BadToolSet)):
        book.take(kit.pack("2026-12-25", {**kit.row("a.example", [kit.tool()]), **bad}))
    assert not (tmp_path / "entries.jsonl").exists() and book.size == 0


def test_not_a_readings_file(kit):
    for data in (b"", b"plain", kit.pack("2026-12-25", type="other"), kit.pack("../../x"), kit.pack("2026-12-25", browser="x" * 99)):
        with pytest.raises(Refused):
            parse_readings(data)
    twice = kit.row("a.example", [kit.tool()])
    with pytest.raises(Refused, match="repeated"):
        parse_readings(kit.pack("2026-12-25", twice, twice))


def test_checkpoint_tiles_and_proofs_agree(tmp_path, kit):
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-25", *(kit.row(f"s{i}.example", [kit.tool(f"t{i}")]) for i in range(300))))
    note = parse_note(book.sign())
    assert verify_log_signature(note, VerifierKey.parse(book.vkey()))
    head = parse_checkpoint_text(note.text)
    assert (head.origin, head.tree_size) == (ORIGIN, 301)
    tiles = book.tiles()
    assert set(tiles) == {"tile/0/000", "tile/0/001.p/45", "tile/1/000.p/1", "tile/entries/000", "tile/entries/001.p/45"}
    data, leaves = tiles["tile/entries/000"] + tiles["tile/entries/001.p/45"], []
    while data:
        size = int.from_bytes(data[:2], "big")
        leaves.append(merkle.leaf_hash(data[2:2 + size]))
        data = data[2 + size:]
    assert b"".join(leaves) == tiles["tile/0/000"] + tiles["tile/0/001.p/45"]
    for i in (0, 255, 300):
        assert merkle.verify_inclusion(leaves[i], i, 301, merkle.inclusion_proof(i, 301, book.node), head.root)


def test_a_shortened_or_rewritten_log_is_not_signed_again(tmp_path, kit):
    book = Book.open(tmp_path)
    book.take(kit.pack("2026-12-25", kit.row("a.example", [kit.tool()])))
    book.sign()
    path = tmp_path / "entries.jsonl"
    whole = path.read_bytes()
    path.write_bytes(whole.splitlines(keepends=True)[0])
    with pytest.raises(KeyMismatch):
        Book.open(tmp_path)
    path.write_bytes(whole.replace(b'"tools":1', b'"tools":2'))
    with pytest.raises(KeyMismatch):
        Book.open(tmp_path)
    path.write_bytes(whole)
    (tmp_path / "key" / "ed25519.seed").unlink()
    with pytest.raises(KeyMismatch):
        Book.open(tmp_path).sign()


def test_the_day_entry_covers_every_reading(tmp_path, kit):
    import gzip
    book, packed = Book.open(tmp_path), kit.pack("2026-12-25", kit.row("a.example", [kit.tool()]), kit.row("b.example", status="refused"))
    day = book.take(packed)
    assert day["readings"] == "sha256-" + base64.b64encode(hashlib.sha256(gzip.decompress(packed)).digest()).decode()
    assert day["read"] == 2 and day["withTools"] == 1


def test_digest_follows_what_an_agent_acts_on(kit):
    base = kit.tool(inputSchema={"type": "object", "properties": {"q": {"type": "string"}}}, annotations={"readOnlyHint": True})
    assert digest([base, kit.tool("b")]) == digest([kit.tool("b"), base])
    assert digest([{**base, "script": "cdn1.example"}]) == digest([{**base, "script": "cdn2.example"}])
    for change in ({"annotations": {"readOnlyHint": False}}, {"description": "x"}, {"form": {"autosubmit": True}}, {"title": "T"}, {"frame": "x.example"}):
        assert digest([{**base, **change}]) != digest([base])


def test_first_registration_of_a_name_counts_and_bad_text_is_kept_readable(kit):
    assert canonical([kit.tool(description="first"), kit.tool(description="second")]) == [kit.tool(description="first")]
    assert json.loads(json.dumps(canonical([kit.tool(description="\ud83d")])))[0]["description"] == "\ufffd"
    deep = {}
    for _ in range(80):
        deep = {"a": deep}
    with pytest.raises(BadToolSet):
        canonical([kit.tool(inputSchema=deep)])
