"""The public evidence page must work without the live log or network."""
import re
import subprocess
import sys
from pathlib import Path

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
