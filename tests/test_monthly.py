"""HISTOR Monthly: the count's rules and the pages that are cited."""
import gzip
import importlib.util
import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent / "monthly"


def load(name):
    spec = importlib.util.spec_from_file_location("histor_monthly_" + name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


K, P = load("count"), load("page")


def change(**k):
    return json.dumps({"added": [], "removed": [], "modified": [], **k}, separators=(",", ":"))


def fixture(tmp_path, end="A"):
    described = change(modified=[{"tool": "t", "fields": {"description": [["=", "a "], ["-", "x"], ["+", "y"]]}}])
    rows = ["T", "1|remote|a.example|https://a.example/mcp", "2|remote|b.example|https://b.example/mcp", "3|remote|c.example|https://c.example/mcp?x=1|2",
            "4|remote|big.example|https://big.example/1", "5|remote|hidden.example|https://hidden.example/mcp", "H", "big.example|1001", "C",
            f"1|p1|2026-12-22T00:00:00Z|>|1.0>1.0|{described}", "2|p2|2027-01-19T00:00:00.5Z|>|1.0>2.0|" + change(added=["n"]), f"4|p|2026-12-23T00:00:00Z|>|>|{described}",
            "L", "1|p1", "2|q"] + ([end] if end else [])
    (tmp_path / "e.gz").write_bytes(gzip.compress("\n".join(rows).encode()))
    base = [{"type": "histor.baseline/v1"}] + [{"endpoint": f"https://{h}"} for h in ("a.example/mcp", "b.example/mcp", "c.example/mcp?x=1|2", "big.example/1")]
    (tmp_path / "b.gz").write_bytes(gzip.compress("\n".join(map(json.dumps, base)).encode()))
    return str(tmp_path / "e.gz"), str(tmp_path / "b.gz")


def test_window_is_thirty_days_in_every_month():
    for m in ("2026-12", "2027-01", "2027-03"):
        a, b = K.window(m)
        assert (b - a).days == 30 and b.day == 20 and (b.hour, b.minute) == (16, 30)


def test_count_leaves_out_big_hosts_and_what_the_baseline_does_not_name(tmp_path):
    r, rows, counted = K.count("2027-01", *fixture(tmp_path))
    assert (r["servers"], r["changed"], r["serverVersionDidNotMove"], r["backToThePinnedSet"]) == (3, 2, 1, 1)
    assert r["firstChange"]["only descriptions changed"] == 1 and r["firstChange"]["tools were added"] == 1
    assert len(r["stillMatchingByDay"]) == 31 and r["stillMatchingByDay"][0] == 100.0 and r["stillMatchingByDay"][-1] == 33.3
    assert counted == sorted(counted) and not any("big" in e or "hidden" in e for e in counted)


def test_a_cut_export_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="cut short"):
        K.count("2027-01", *fixture(tmp_path, end=""))


def test_same_servers_are_compared_in_both_windows(tmp_path):
    e, b = fixture(tmp_path)
    old = tmp_path / "old"
    old.mkdir()
    (old / "counted.txt.gz").write_bytes(gzip.compress(b"https://a.example/mcp\nhttps://b.example/mcp\nhttps://gone.example/mcp"))
    (old / "first-changes.csv").write_text("endpoint,x\nhttps://b.example/mcp,1\nhttps://gone.example/mcp,1\n")
    (old / "summary.json").write_text('{"issue":"2026-12"}')
    K.main("2027-01", e, b, str(tmp_path / "new"), str(old))
    assert json.loads((tmp_path / "new" / "summary.json").read_text())["sameServers"] == {"previousIssue": "2026-12", "servers": 2, "changedShare": 100.0, "changedShareThen": 50.0}


def test_pages_cite_the_issue_and_name_no_verdict(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "HERE", tmp_path)
    data = tmp_path / "d"
    K.main("2027-01", *fixture(tmp_path), str(data / "2027-01"))
    meta = {"issue": "2027-01", "number": 1, "published": "2027-01-21", "title": "A <title>", "doi": "10.5281/zenodo.1"}
    (tmp_path / "issues.json").write_text(json.dumps([meta]))
    P.main(str(data), str(tmp_path / "o"))
    page, series = (tmp_path / "o" / "2027-01" / "index.html").read_text(), (tmp_path / "o" / "index.html").read_text()
    assert "A &lt;title&gt;" in page and "<title>A &lt;title&gt;" in page and "https://doi.org/10.5281/zenodo.1" in page
    assert "histor-monthly-2027-01.pdf" in page and "doi = {10.5281/zenodo.1}" in (tmp_path / "o" / "2027-01" / "cite.bib").read_text()
    assert "20 February 2027" in series and P.following("2027-12").isoformat() == "2028-01-20"
    text = re.sub(r"<[^>]+>", " ", page + series).lower()
    assert not re.search(r"block[- ]tier|malicious|\bunsafe\b|dangerous", text)
    (tmp_path / "issues.json").write_text(json.dumps([{**meta, "number": 2}]))
    with pytest.raises(SystemExit):
        P.main(str(data), str(tmp_path / "o"))
