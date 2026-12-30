"""The public evidence page must work without the live log or network."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from histor.checkpoint import VerifierKey, parse_note, verify_cosignature, verify_log_signature

ROOT = Path(__file__).resolve().parents[1]


def test_research_evidence(tmp_path):
    subprocess.run([sys.executable, ROOT / "scripts/research_index.py", tmp_path], check=True)
    links = set()
    for lang in ("en", "ru", "fr", "es", "zh"):
        page = (tmp_path / ("index.html" if lang == "en" else f"{lang}.html")).read_text()
        assert f'<html lang="{lang}">' in page
        assert page.count('aria-current="page"') == 1
        assert page.count('<link rel="alternate"') == 5
        assert "Microsoft" in page and "Meta" in page and "RugSnare" in page
        hrefs = set(re.findall(r'<a [^>]*href="([^"]+)"', page))
        assert not links or hrefs == links
        links = hrefs
        for href in links:
            if href.startswith("#"):
                assert f'id="{href[1:]}"' in page
            elif not href.startswith(("https://", "/")):
                assert (tmp_path / href).exists()
    for paper, pages in (("2612.17637", [1, 13]), ("2612.25397", [4, 5, 13]), ("2612.30297", [2, 3, 12])):
        for number in pages:
            assert f"https://arxiv.org/pdf/{paper}v1#page={number}" in links
    assert any(url.endswith("#appendix-C-3") for url in links)
    assert "checkpoint-104243.txt" in links and "ed25519-104243.txt" in links
    note = parse_note((tmp_path / "checkpoint-104243.txt").read_text())
    assert note.text.splitlines()[:2] == ["logs.modelmarket.dev/log/v2", "104243"]
    log, *witnesses = [
        VerifierKey.parse(line) for line in (tmp_path / "ed25519-104243.txt").read_text().splitlines()
    ]
    assert verify_log_signature(note, log)
    assert len({key.name for key in witnesses}) == 7
    for key in witnesses:
        assert key.type_byte == 4
        assert any(verify_cosignature(note.text, sig, key) is not None for sig in note.signatures)


def test_homepage_cites_researchers_in_each_language(tmp_path):
    subprocess.run([sys.executable, ROOT / "scripts/research_index.py", tmp_path], check=True)
    home = (ROOT / "docs/landing/index.html").read_text()
    hero = home.split('<section class="hero">', 1)[1].split('</section>', 1)[0]
    for lang in ("en", "ru", "fr", "es", "zh"):
        path = "" if lang == "en" else f"{lang}.html"
        url = f"https://histor.modelmarket.dev/datasets/research/{path}"
        page = (tmp_path / (path or "index.html")).read_text()
        assert f'<link rel="canonical" href="{url}">' in page
        links = re.findall(rf'<a lang="{lang}" href="{re.escape(url)}">(.*?)</a>', hero, re.S)
        assert len(links) == 1
        assert all(name in links[0] for name in ("Microsoft", "Meta", "HISTOR"))


def test_reuse_evidence_and_citations(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from cite_index import works_html
    from research_index import LANGS, build

    build(tmp_path)
    works = works_html()
    release = "https://github.com/Paraphern/rugsnare/pull/87"
    split = "https://github.com/HazemOraby/ASGP/blob/85242e2f5b057f0a79b0a85f94876c32c929c57a/ai/results/v6/data.json#L612-L619"
    assert release in works and split in works
    assert "ietf-wg-scitt/examples" not in works
    for lang in LANGS:
        page = (tmp_path / ("index.html" if lang == "en" else f"{lang}.html")).read_text()
        section = page.split('<section id="reuse">', 1)[1].split('</section>', 1)[0]
        assert 'href="#reuse"' in page and page.count('id="rugsnare"') == 1
        for key, counts, sources in (
            ("rugsnare", (61912, 26283), (release, "#a-return-in-the-public-record", "/api/v1/labels/")),
            ("asgp", (3000, 2427, 270, 303), (split, "MANIFEST_v6.json#L216-L237", "DECISIONS.md#L192-L195")),
            ("scitt", (5, 38, 78), ("#issuecomment-8089940967", "#issuecomment-8118416035",
                                    "/datasets/log-fork-2026-12-08/vectors/")),
            ("weekly", (4282, 35329), ("#mcp-tools-changed-quietly-and-someone-was-watching",
                                      "/blog/4282-mcp-servers-", "/blog/four-observers-")),
        ):
            article = section.split(f'id="{key}">', 1)[1].split("</article>", 1)[0]
            assert all(source in article for source in sources)
            body = re.sub(r"<time>.*?</time>|<[^>]+>", " ", article.split('<div class="links">')[0])
            numbers = re.findall(r"\d+", re.sub(r"(?<=\d)[,\s](?=\d)", "", body))
            assert all(str(count) in numbers for count in counts)
        crawlcheck = page.split('id="crawlcheck">', 1)[1].split("</article>", 1)[0]
        assert all(item in crawlcheck for item in ("94", "mcp-tool-set-digest/1", "Node.js", "Python",
                                                   "50943322251", "CHANGELOG.md#L3-L7"))


def test_publish_switches_only_after_the_complete_build(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import research_index

    script = ROOT / "scripts/research_index.py"
    subprocess.run([sys.executable, script, "--publish", tmp_path], check=True)
    live = tmp_path / "research-pages"
    first = live.resolve()
    files = {f.name: f.read_bytes() for f in live.iterdir()}
    assert files.keys() == {"index.html", "ru.html", "es.html", "fr.html", "zh.html",
                            research_index.NOTE, research_index.KEYS}
    subprocess.run([sys.executable, script, "--publish", tmp_path], check=True)
    second = live.resolve()
    assert first != second
    for build in (first, second):
        assert {f.name: f.read_bytes() for f in build.iterdir()} == files

    # A missing late translation stops the build after the earlier pages were written.
    source = tmp_path / "source"
    source.mkdir()
    for f in research_index.SOURCE.iterdir():
        if f.is_file() and f.name != "zh.json":
            (source / f.name).write_bytes(f.read_bytes())
    monkeypatch.setattr(research_index, "SOURCE", source)
    with pytest.raises(FileNotFoundError):
        research_index.publish(tmp_path)
    assert live.resolve() == second
