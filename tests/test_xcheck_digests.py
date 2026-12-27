"""histor/digest_xcheck.py: another observer's tool-set digests against HISTOR's timeline, with room for a server
that changed between the two reads."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from histor import digest_xcheck as xc

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "xcheck_digests.py"

A = "sha256-" + "A" * 43 + "="
B = "sha256-" + "B" * 43 + "="
C = "sha256-" + "C" * 43 + "="
NAME, URL = "io.github.example/tools", "https://tools.example/mcp"
HISTOR = "https://histor.test"

# HISTOR read A from the 1st to the 3rd at noon, B from the 4th at noon on; one failed read without a digest.
TIMELINE = [
    {"from": "2026-11-01T12:00:00Z", "until": "2026-11-03T12:00:00Z", "toolSetDigest": A, "status": "ok"},
    {"from": "2026-11-03T18:00:00Z", "until": "2026-11-03T18:00:00Z", "toolSetDigest": None, "status": "error"},
    {"from": "2026-11-04T12:00:00Z", "until": "2026-11-06T12:00:00Z", "toolSetDigest": B, "status": "ok"},
]


def fetcher(records):
    calls = []

    def fetch(url):
        calls.append(url)
        tid = url.rsplit("/", 1)[-1]
        if tid not in records:
            raise xc.NotListed(url)
        return records[tid]

    fetch.calls = calls
    return fetch


def run(rows, records=None, window=24):
    tid = xc.target_id(NAME, URL)
    return xc.xcheck(rows, fetcher(records if records is not None else {tid: {"timeline": TIMELINE}}), HISTOR, window)


def row(digest, at, name=NAME, url=URL):
    return {"name": name, "endpoint": url, "digest": digest, "read_at": at}


def test_target_id_is_histors():
    # The id HISTOR serves for CrawlCheck's own server (checked against the live API on 2026-11-07).
    assert xc.target_id("io.github.emmanuelorta/crawlcheck", "https://crawlcheck.io/mcp") == "5a5b50f1ee6c3444"


def test_verdicts():
    report = run([
        row(A, "2026-11-02T00:00:00Z"),   # inside HISTOR's A run
        row(B, "2026-11-04T00:00:00Z"),   # between the A and B runs: either neighbour counts
        row(A, "2026-11-04T13:00:00Z"),   # B was in force, A seen 25 h earlier: outside a 24 h window
        row(A, "2026-11-04T11:00:00Z"),   # gap: A is the earlier neighbour
        row(B, "2026-11-03T00:00:00Z"),   # A in force, B first seen 36 h later: outside the window
        row(B, "2026-11-03T12:00:00Z"),   # HISTOR read A then; B seen 24 h later, within the window: changed between reads
        row(C, "2026-11-05T00:00:00Z"),   # HISTOR never saw C
        row(C, "2026-12-20T00:00:00Z"),   # far after HISTOR's last read: nothing to compare inside the window
    ])
    assert [r["verdict"] for r in report["rows"]] == [
        "agree", "agree", "disagree", "agree", "disagree", "agree_nearby", "disagree", "histor_no_digest"]
    assert report["counts"]["disagree"] == 3
    assert report["rows"][6]["histor_at_read"] == B
    assert all(s["digest"] for r in report["rows"] for s in r.get("histor_seen", []))


def test_a_read_while_histor_could_not_read_the_server_is_not_a_disagreement():
    """family.polypad/polypad, 2026-11-28: its robots.txt began to disallow the endpoint at 15:24Z, CrawlCheck read
    two new lists that night, and the comparison of the 29th set them against HISTOR's last digest from before."""
    tid = xc.target_id(NAME, URL)
    timeline = [
        {"from": "2026-11-28T04:17:43Z", "until": "2026-11-28T14:54:46Z", "toolSetDigest": A, "status": "ok"},
        {"from": "2026-11-28T15:24:51Z", "until": "2026-11-29T06:57:27Z", "toolSetDigest": None, "status": "robots-disallowed"},
    ]
    report = run([row(B, "2026-11-28T23:25:34Z"), row(A, "2026-11-28T23:25:34Z"), row(B, "2026-11-28T15:00:00Z")],
                 {tid: {"timeline": timeline}})
    blind, same, earlier = report["rows"]
    assert blind["verdict"] == "histor_robots" and "robots-disallowed" in blind["note"]
    assert blind["robots"] == "robots-disallowed"           # no current detail in this record: the status at the time
    assert blind["histor_at_read"] == A                      # still shown: it is what HISTOR holds, from before
    assert same["verdict"] == "agree"                        # HISTOR's last digest, 8.5 h earlier: the neighbour
    assert earlier["verdict"] == "disagree"                  # read after HISTOR's last digest, before its first refusal
    # A failed attempt between two successful ones is no excuse: the later digest is in the window.
    gap = run([row(C, "2026-11-03T19:00:00Z")])
    assert gap["rows"][0]["verdict"] == "disagree"
    # The server came back with another list inside the window: compared with it.
    back = [*timeline, {"from": "2026-11-29T08:00:00Z", "until": "2026-11-29T09:00:00Z", "toolSetDigest": C, "status": "ok"}]
    assert run([row(B, "2026-11-28T23:25:34Z")], {tid: {"timeline": back}})["rows"][0]["verdict"] == "disagree"
    assert run([row(C, "2026-11-28T23:25:34Z")], {tid: {"timeline": back}})["rows"][0]["verdict"] == "agree"


def test_the_set_read_after_initialize_is_its_own_verdict():
    tid = xc.target_id(NAME, URL)
    record = {"timeline": TIMELINE, "otherRevision": {"protocolVersion": "2025-06-18", "toolSetDigest": C,
                                                      "readAt": "2026-11-05T06:00:00Z", "besideToolSetDigest": B}}
    report = run([row(C, "2026-11-05T00:00:00Z"), row(B, "2026-11-05T00:00:00Z")], {tid: record})
    assert [r["verdict"] for r in report["rows"]] == ["agree_other_revision", "agree"]
    assert report["rows"][0]["other_revision"] == {"protocolVersion": "2025-06-18", "readAt": "2026-11-05T06:00:00Z"}
    assert report["counts"]["agree_other_revision"] == 1 and report["counts"]["disagree"] == 0
    assert "| agree_other_revision | 1 |" in xc.markdown(report)
    assert f"| agree_other_revision | {NAME} |" in xc.markdown(report)      # listed with the rows worth a look
    # A HISTOR whose record has no otherRevision judges as before.
    assert run([row(C, "2026-11-05T00:00:00Z")])["rows"][0]["verdict"] == "disagree"


def test_wider_window_turns_changes_into_nearby():
    report = run([row(A, "2026-11-04T13:00:00Z"), row(B, "2026-11-03T00:00:00Z")], window=48)
    assert [r["verdict"] for r in report["rows"]] == ["agree_nearby", "agree_nearby"]


def test_not_listed_bad_rows_and_hex_digests():
    hex_a = xc.base64.b64decode(A[len("sha256-"):]).hex()
    report = run([
        row("sha256:" + hex_a, "2026-11-02T00:00:00Z"),
        row(A, "2026-11-02T00:00:00Z", name="io.github.other/x"),
        {"name": NAME, "endpoint": URL, "digest": "not-a-digest", "read_at": "2026-11-02T00:00:00Z"},
        {"server": NAME, "url": URL, "tools_jcs_sha256": A},
    ])
    assert [r["verdict"] for r in report["rows"]] == ["agree", "not_listed", "bad_row", "bad_row"]
    assert report["rows"][0]["digest"] == A
    assert "digest" in report["rows"][2]["note"] and "read_at" in report["rows"][3]["note"]


def test_input_formats():
    data = [row(A, "2026-11-02T00:00:00Z")]
    as_json = json.dumps(data)
    as_object = json.dumps({"servers": data})
    as_lines = "\n".join(json.dumps(r) for r in data) + "\n"
    as_csv = "name,endpoint,digest,read_at\n" + f"{NAME},{URL},{A},2026-11-02T00:00:00Z\n"
    for text in (as_json, as_object, as_lines, as_csv):
        assert xc.read_rows(text) == [{k: str(v) for k, v in data[0].items()}] or xc.read_rows(text) == data


def test_a_server_the_other_side_could_not_read_is_its_own_verdict():
    # CrawlCheck's shared list: digest null and an outcome when tools/list could not be read.
    report = run([{"name": NAME, "endpoint": URL, "digest": None, "read_at": "2026-11-02T00:00:00Z",
                   "outcome": "http_503"}])
    assert report["rows"][0]["verdict"] == "theirs_no_digest"
    assert report["rows"][0]["note"] == "http_503"
    assert report["counts"]["theirs_no_digest"] == 1 and report["counts"]["bad_row"] == 0


def test_crawlcheck_change_feed_is_read_as_published():
    feed = {"kind": "crawlcheck-mcp-tool-changes", "v": 1, "events": [
        # Recorded before CrawlCheck added RFC 8785 digests: no row.
        {"server": NAME, "url": URL, "at": "2026-11-06T10:00:00Z", "tools_sha256_after": "ab" * 32},
        {"server": NAME, "url": URL, "at": "2026-11-05T00:00:00Z", "event_id": "e1",
         "tools_jcs_sha256_after": B, "tools_jcs_sha256_before": A, "previous_read_at": "2026-11-02T00:00:00Z"},
        {"server": NAME, "url": URL, "at": "2026-11-05T00:00:00Z", "tools_jcs_sha256_after": B},  # the same read again
    ]}
    rows = xc.read_rows(json.dumps(feed))
    assert [(r["digest"], r["read_at"]) for r in rows] == [(B, "2026-11-05T00:00:00Z"), (A, "2026-11-02T00:00:00Z")]
    tid = xc.target_id(NAME, URL)
    fetch = fetcher({tid: {"timeline": TIMELINE}})
    report = xc.xcheck(rows, fetch, HISTOR)
    assert [r["verdict"] for r in report["rows"]] == ["agree", "agree"]
    assert report["rows"][0]["event_id"] == "e1"
    assert len(fetch.calls) == 1, "one HISTOR request per server"


def test_markdown_lists_only_rows_that_need_a_look(tmp_path):
    report = run([row(A, "2026-11-02T00:00:00Z"), row(C, "2026-11-05T00:00:00Z")])
    md = xc.markdown(report)
    assert "| disagree | 1 |" in md and C in md and A not in md.split("| verdict | server |")[1]


def test_cli_exit_status(tmp_path, monkeypatch):
    theirs = tmp_path / "theirs.json"
    theirs.write_text(json.dumps([row(C, "2026-11-05T00:00:00Z")]))
    tid = xc.target_id(NAME, URL)
    monkeypatch.setattr(xc, "fetch_json", fetcher({tid: {"timeline": TIMELINE}}))
    out = tmp_path / "report.json"
    assert xc.main([str(theirs), "--histor", HISTOR, "--out", str(out), "--pause", "0"]) == 1
    assert json.loads(out.read_text())["counts"]["disagree"] == 1
    theirs.write_text(json.dumps([row(A, "2026-11-02T00:00:00Z")]))
    assert xc.main([str(theirs), "--histor", HISTOR, "--pause", "0"]) == 0
    assert xc.main([str(tmp_path / "missing.json")]) == 2


def test_the_script_runs_from_a_checkout(tmp_path):
    """scripts/xcheck_digests.py loads the module by path: no installed package needed."""
    missing = subprocess.run([sys.executable, "-I", str(SCRIPT), str(tmp_path / "none.json")], capture_output=True, text=True)
    assert missing.returncode == 2 and "cannot read" in missing.stderr


def test_json_lines_with_a_raw_line_separator_inside_a_string_stay_one_row():
    rows = [{"name": "io.example/a", "note": "one two three\x85four"}, {"name": "io.example/b"}]
    text = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    assert xc.read_rows(text) == rows


def older_fetcher(pages):
    """A HISTOR whose server page starts on the 4th; `pages` maps a `?at=` stamp to what that form returns."""
    calls = []

    def fetch(url):
        calls.append(url)
        if "?at=" in url:
            stamp = url.split("?at=", 1)[1].replace("%3A", ":")
            return pages(stamp)
        return {"timeline": [{**TIMELINE[2], "count": xc.PAGE_READS}]}  # a full page: older reads exist

    fetch.calls = calls
    return fetch


def test_a_read_older_than_the_newest_history_is_judged_around_its_own_time():
    rows = [row(A, "2026-11-02T00:00:00Z"), row(B, "2026-11-02T00:00:00Z"), row(B, "2026-11-05T12:00:00Z")]
    fetch = older_fetcher(lambda stamp: {"timelineAt": stamp, "timeline": TIMELINE[:2]})
    report = xc.xcheck(rows, fetch, HISTOR)
    # Against the newest history alone the first row would be "disagree" and the second "agree".
    assert [r["verdict"] for r in report["rows"]] == ["agree", "disagree", "agree"]
    assert [u.split("?")[1] for u in fetch.calls if "?" in u] == ["at=2026-11-02T00%3A00%3A00Z"], "asked once per read"


def test_a_histor_without_the_older_form_leaves_the_read_uncompared():
    fetch = older_fetcher(lambda stamp: {"timeline": TIMELINE[2:]})  # the parameter is ignored: the newest page again
    report = xc.xcheck([row(A, "2026-11-02T00:00:00Z")], fetch, HISTOR)
    assert report["rows"][0]["verdict"] == "histor_out_of_reach"
    assert report["counts"]["histor_out_of_reach"] == 1 and report["counts"]["disagree"] == 0
    assert "histor_out_of_reach" in xc.markdown(report)


def test_a_whole_history_is_not_asked_for_again():
    tid = xc.target_id(NAME, URL)
    for timeline, verdict in (([], "histor_no_digest"), ([{**TIMELINE[2], "count": 5}], "histor_no_digest")):
        fetch = fetcher({tid: {"timeline": timeline}})
        report = xc.xcheck([row(A, "2026-11-02T00:00:00Z")], fetch, HISTOR)
        assert report["rows"][0]["verdict"] == verdict and len(fetch.calls) == 1, "a server first read later"


class _Body:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.data


def test_a_request_is_tried_again_across_a_restart(monkeypatch):
    import urllib.error

    answers = [ConnectionResetError(104, "Connection reset by peer"),
               urllib.error.HTTPError("http://h/x", 503, "restarting", None, None), _Body(b'{"timeline": []}')]
    slept = []

    def urlopen(req, timeout):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(xc.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(xc.time, "sleep", slept.append)
    assert xc.fetch_json("http://h/x") == {"timeline": []}
    assert slept == list(xc.RETRY_PAUSES[:2])


def test_other_errors_are_not_retried(monkeypatch):
    import urllib.error

    import pytest

    calls = []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 500 if len(calls) == 1 else 404, "no", None, None)

    monkeypatch.setattr(xc.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(xc.time, "sleep", lambda s: None)
    with pytest.raises(urllib.error.HTTPError):
        xc.fetch_json("http://h/x")
    with pytest.raises(xc.NotListed):
        xc.fetch_json("http://h/x")
    assert len(calls) == 2

    def refused(req, timeout):
        calls.append("refused")
        raise ConnectionRefusedError(111, "Connection refused")

    monkeypatch.setattr(xc.urllib.request, "urlopen", refused)
    with pytest.raises(ConnectionRefusedError):
        xc.fetch_json("http://h/x")
    assert calls.count("refused") == len(xc.RETRY_PAUSES) + 1


def test_a_stated_rate_limit_is_waited_out(monkeypatch):
    import email.message
    import urllib.error

    import pytest

    def refusal(code, **headers):
        h = email.message.Message()
        for k, v in headers.items():
            h[k.replace("_", "-")] = v
        return urllib.error.HTTPError("https://api.github.com/repos/o/r/commits/main", code, "rate limit exceeded", h, None)

    assert xc.rate_limit_wait(refusal(403, X_RateLimit_Remaining="0", X_RateLimit_Reset="1000"), now=400) == 605
    assert xc.rate_limit_wait(refusal(429, Retry_After="30")) == 35
    assert xc.rate_limit_wait(refusal(403, X_RateLimit_Remaining="12", X_RateLimit_Reset="1000"), now=400) is None, "a plain 403"
    assert xc.rate_limit_wait(refusal(403, X_RateLimit_Remaining="0", X_RateLimit_Reset="99999"), now=400) is None, "too long"
    assert xc.rate_limit_wait(refusal(500, Retry_After="30")) is None
    assert xc.rate_limit_wait(refusal(429, Retry_After="soon")) is None

    answers = [refusal(403, X_RateLimit_Remaining="0", X_RateLimit_Reset="0"), _Body(b'{"sha": "abc"}')]
    slept = []
    monkeypatch.setattr(xc.urllib.request, "urlopen", lambda req, timeout: _raise_or_return(answers.pop(0)))
    monkeypatch.setattr(xc.time, "sleep", slept.append)
    assert xc.fetch_json("https://api.github.com/repos/o/r/commits/main") == {"sha": "abc"}
    assert slept == [5.0]

    always = [refusal(429, Retry_After="1") for _ in range(3)]
    monkeypatch.setattr(xc.urllib.request, "urlopen", lambda req, timeout: _raise_or_return(always.pop(0)))
    with pytest.raises(urllib.error.HTTPError):
        xc.fetch_json("https://example.org/list.json")
    assert not always, "waited twice, then gave up"


def _raise_or_return(answer):
    if isinstance(answer, Exception):
        raise answer
    return answer


URL_NEW = URL + "/setup"
MOVED = {"kind": "crawlcheck-mcp-tool-changes", "events": [
    # The listing moved from URL to URL_NEW between the two reads; the later event names the new address only.
    {"server": NAME, "url": URL_NEW, "event_id": "e2", "at": "2026-11-05T12:00:00Z", "tools_jcs_sha256_after": B,
     "previous_read_at": "2026-11-02T00:00:00Z", "tools_jcs_sha256_before": A},
]}
EARLIER_EVENT = {"server": NAME, "url": URL, "event_id": "e1", "at": "2026-11-02T00:00:00Z", "tools_jcs_sha256_after": A,
                 "previous_read_at": "2026-10-20T00:00:00Z", "tools_jcs_sha256_before": None}


def moved_fetcher(registry_down=False):
    old, new = xc.target_id(NAME, URL), xc.target_id(NAME, URL_NEW)
    pages = {old: {"timeline": TIMELINE[:1]}, new: {"timeline": TIMELINE[2:]}}
    calls = []

    def fetch(url):
        calls.append(url)
        if "/servers?q=" in url:
            # HISTOR's search: the listing's present address only, as for a listing that left its old one.
            return {"servers": [{"name": NAME, "endpoint": URL_NEW},
                                {"name": NAME + "-other", "endpoint": "https://elsewhere.example/mcp"},
                                {"name": NAME, "endpoint": "npm:example"}]}
        if url.startswith(xc.REGISTRY):
            if registry_down:
                raise OSError("registry unreachable")
            return {"servers": [{"server": {"name": NAME, "version": "2", "remotes": [{"url": URL_NEW}]}},
                                {"server": {"name": NAME, "version": "1", "remotes": [{"url": URL}]}}]}
        tid = url.rsplit("/", 1)[-1]
        if tid not in pages:
            raise xc.NotListed(url)
        return pages[tid]

    fetch.calls = calls
    return fetch


def test_an_earlier_read_is_judged_at_the_address_the_listing_had_then():
    rows = xc.crawlcheck_feed_rows(MOVED)
    assert [(r["digest"], r.get("earlier", False)) for r in rows] == [(xc.normalise_digest(B) and B, False), (A, True)]
    fetch = moved_fetcher()
    report = xc.xcheck(rows, fetch, HISTOR)
    after, before = report["rows"]
    assert after["verdict"] == "agree" and "endpoint_then" not in after
    assert before["verdict"] == "agree" and before["endpoint_then"] == URL and before["endpoint"] == URL_NEW
    assert before["id"] == xc.target_id(NAME, URL)
    assert sum("/servers?q=" in u for u in fetch.calls) == 1
    assert sum(u.startswith(xc.REGISTRY) for u in fetch.calls) == 1
    assert report["counts"]["disagree"] == 0
    # Without the registry the earlier address is unknown: the row keeps the verdict of the address it names.
    report = xc.xcheck(rows, moved_fetcher(registry_down=True), HISTOR)
    assert [r["verdict"] for r in report["rows"]] == ["agree", "histor_no_digest"]


def test_an_earlier_read_that_is_some_events_own_read_is_not_counted_twice():
    feed = {**MOVED, "events": [*MOVED["events"], EARLIER_EVENT]}
    rows = xc.crawlcheck_feed_rows(feed)
    assert [(r["endpoint"], r["digest"], r["read_at"]) for r in rows] == [
        (URL_NEW, B, "2026-11-05T12:00:00Z"), (URL, A, "2026-11-02T00:00:00Z")]
    assert not any(r.get("earlier") for r in rows)


def test_an_earlier_read_that_agrees_nowhere_keeps_the_verdict_of_its_own_address():
    fetch = moved_fetcher()
    rows = [{**r, "digest": C} if r.get("earlier") else r for r in xc.crawlcheck_feed_rows(MOVED)]
    report = xc.xcheck(rows, fetch, HISTOR)
    # At the address the row names HISTOR has no read near that time; at the other one it read A, not C.
    assert [r["verdict"] for r in report["rows"]] == ["agree", "histor_no_digest"]
    assert "endpoint_then" not in report["rows"][1] and report["rows"][1]["id"] == xc.target_id(NAME, URL_NEW)


def test_a_read_in_another_protocol_revision_is_named_not_counted_as_disagreement():
    # MCP Transparency Log rows carry protocol_version from 2 December 2026 (histor#13).
    tid = xc.target_id(NAME, URL)
    timeline = [{**r, "protocolVersion": "2026-07-28"} for r in TIMELINE]
    theirs = {**row(C, "2026-11-05T00:00:00Z"), "protocol_version": "2025-06-18"}
    report = run([theirs], {tid: {"timeline": timeline}})
    got = report["rows"][0]
    assert got["verdict"] == "differ_other_revision"
    assert got["protocol"] == {"theirs": "2025-06-18", "histor": "2026-07-28"}
    assert got["note"] == "read in 2025-06-18; HISTOR's read at that time was in 2026-07-28"
    assert report["counts"]["disagree"] == 0 and report["counts"]["differ_other_revision"] == 1
    assert f"| differ_other_revision | {NAME} |" in xc.markdown(report)
    # The same revision on both sides: still a disagreement, with the revisions recorded.
    same = run([{**theirs, "protocol_version": "2026-07-28"}], {tid: {"timeline": timeline}})["rows"][0]
    assert same["verdict"] == "disagree" and same["protocol"] == {"theirs": "2026-07-28", "histor": "2026-07-28"}
    # HISTOR's record without protocolVersion, or a row without one: judged as before.
    assert run([theirs])["rows"][0]["verdict"] == "disagree"
    assert run([row(C, "2026-11-05T00:00:00Z")], {tid: {"timeline": timeline}})["rows"][0]["verdict"] == "disagree"
    # The set HISTOR read after initialize still wins: it is an agreement, not just a different revision.
    record = {"timeline": timeline, "otherRevision": {"protocolVersion": "2025-06-18", "toolSetDigest": C,
                                                      "readAt": "2026-11-05T06:00:00Z", "besideToolSetDigest": B}}
    assert run([theirs], {tid: record})["rows"][0]["verdict"] == "agree_other_revision"
    # Agreement is unaffected by the field.
    assert run([{**row(B, "2026-11-05T00:00:00Z"), "protocolVersion": "2025-06-18"}],
               {tid: {"timeline": timeline}})["rows"][0]["verdict"] == "agree"


def test_mcpwatch_requested_protocol_is_reported_without_changing_the_verdict():
    read_at = "2026-11-05T00:00:00Z"
    tid = xc.target_id(NAME, URL)
    observed = {"from": read_at, "until": read_at, "toolSetDigest": B, "protocolVersion": "2026-07-28"}
    records = {tid: {"timeline": [observed]}}
    mcpwatch = {**row(C, read_at), "protocol": " 2025-06-18 "}
    report = run([row(C, read_at), mcpwatch], records)
    assert [r["verdict"] for r in report["rows"]] == ["disagree", "disagree"]
    assert report["rows"][0]["protocol"] == {"theirs": None, "histor": "2026-07-28"}
    assert report["rows"][1]["protocol"] == {
        "theirs_requested": "2025-06-18", "theirs": None, "histor": "2026-07-28",
    }
    assert f"| disagree | {NAME} | {URL} | {C} | {B} | 2025-06-18 | unknown | 2026-07-28 |" in xc.markdown(report)

    older_records = {tid: {"timeline": [{**observed, "protocolVersion": None}]}}
    unknown = run([mcpwatch], older_records)["rows"][0]
    assert unknown["protocol"] == {"theirs_requested": "2025-06-18", "theirs": None, "histor": None}

    with_negotiated = {**mcpwatch, "protocol_version": "2026-07-28"}
    got = run([with_negotiated], records)["rows"][0]
    assert got["verdict"] == "disagree"
    assert got["protocol"] == {
        "theirs_requested": "2025-06-18", "theirs": "2026-07-28", "histor": "2026-07-28",
    }


def test_a_same_revision_disagreement_survives_a_timeline_read_in_another_revision():
    read_at = "2026-11-05T00:00:00Z"
    earlier = "2026-11-04T23:00:00Z"
    tid = xc.target_id(NAME, URL)
    same = {"from": earlier, "until": earlier, "toolSetDigest": C, "protocolVersion": "2025-06-18"}
    other = {"from": read_at, "until": read_at, "toolSetDigest": A, "protocolVersion": "2026-07-28"}
    theirs = {**row(A, read_at), "protocol_version": "2025-06-18"}
    for timeline in ([same, other], [other, same]):
        got = run([theirs], {tid: {"timeline": timeline}})["rows"][0]
        assert got["verdict"] == "disagree"
        assert got["histor_at_read"] == C
        assert got["protocol"] == {"theirs": "2025-06-18", "histor": "2025-06-18"}


def test_a_same_revision_handshake_disagreement_survives_a_different_primary_revision():
    read_at = "2026-11-05T00:00:00Z"
    tid = xc.target_id(NAME, URL)
    primary = {"from": read_at, "until": read_at, "toolSetDigest": B, "protocolVersion": "2026-07-28"}
    handshake = {"protocolVersion": "2025-06-18", "toolSetDigest": C, "readAt": "2026-11-04T23:00:00Z"}
    record = {"timeline": [primary], "otherRevision": handshake}
    rows = [{**row(d, read_at), "protocol_version": "2025-06-18"} for d in (A, B, C)]
    report = run(rows, {tid: record})
    assert [r["verdict"] for r in report["rows"]] == ["disagree", "disagree", "agree_other_revision"]
    assert report["rows"][0]["other_revision"] == handshake
    assert report["rows"][0]["protocol"] == {"theirs": "2025-06-18", "histor": "2025-06-18"}
    assert report["rows"][0]["histor_digests_in_window"] == 1
    assert report["rows"][0]["histor_seen"][0]["digest"] == C
    assert f"| disagree | {NAME} | {URL} | {A} | {C} |" in xc.markdown(report)

    expired = {**record, "otherRevision": {**handshake, "readAt": "2026-11-03T23:00:00Z"}}
    assert run(rows[:1], {tid: expired})["rows"][0]["verdict"] == "differ_other_revision"


def test_a_matching_handshake_in_another_revision_cannot_hide_a_comparable_disagreement():
    read_at = "2026-11-05T00:00:00Z"
    tid = xc.target_id(NAME, URL)
    primary = {"from": read_at, "until": read_at, "toolSetDigest": B, "protocolVersion": "2026-07-28"}
    other = {"protocolVersion": "2025-06-18", "toolSetDigest": C, "readAt": "2026-11-04T23:00:00Z"}
    theirs = {**row(C, read_at), "protocol_version": "2026-07-28"}
    got = run([theirs], {tid: {"timeline": [primary], "otherRevision": other}})["rows"][0]
    assert got["verdict"] == "disagree" and got["histor_at_read"] == B


def test_disagreements_are_also_counted_by_endpoint_host():
    gateway = [(f"io.example/gw-{i}", f"https://gateway.example/s{i}/mcp") for i in range(3)]
    records = {xc.target_id(n, u): {"timeline": TIMELINE} for n, u in [*gateway, (NAME, URL)]}
    rows = [row(C, "2026-11-05T00:00:00Z", n, u) for n, u in gateway] + [row(C, "2026-11-05T00:00:00Z")]
    report = xc.xcheck(rows, fetcher(records), HISTOR, 24)
    assert report["counts"]["disagree"] == 4
    assert report["disagree_by_host"] == {"gateway.example": 3}      # a host with one disagreement is not listed
    assert "| gateway.example | 3 |" in xc.markdown(report)
    assert "endpoint host" not in xc.markdown(run([row(B, "2026-11-05T00:00:00Z")]))


def _counter_change(old, new, frm, to, extra=None):
    desc = [["=", "Routes the question to the right one of "], ["-", old], ["+", new], ["=", " tools across 2062 sources"]]
    return {"from_toolset": frm, "to_toolset": to, "observed_at": "2026-11-04T12:00:00Z",
            "summary": {"added": [], "removed": [], "detail": "full", "newAddresses": [], "newAddressesTotal": 0,
                        "modified": [{"tool": "ask", "fields": {"description": desc, **(extra or {})}}]}}


def test_a_server_whose_descriptions_carry_a_live_counter_is_set_apart():
    # gateway.pipeworx.io, 28 November 2026: "one of 7,865 tools" moved twice a day on every server of the gateway.
    tid = xc.target_id(NAME, URL)
    counter = _counter_change("7,865", "7,867", A, B)
    report = run([row(C, "2026-11-04T00:00:00Z")], {tid: {"timeline": TIMELINE, "changes": [counter]}})
    got = report["rows"][0]
    assert got["verdict"] == "differ_numbers_only" and report["counts"]["disagree"] == 0
    assert got["note"] == "every change HISTOR saw in the window only replaced numbers in tool descriptions"
    # Anything else in the change, or a change in the window HISTOR's record does not hold: still a disagreement.
    for changes in ([_counter_change("7,865", "seven thousand", A, B)],
                    [_counter_change("7,865", "7,867", A, B, {"inputSchema": [{"path": "/x"}]})],
                    [{**counter, "summary": {**counter["summary"], "added": ["new_tool"]}}],
                    [{**counter, "summary": {**counter["summary"], "detail": "names-only"}}],
                    [_counter_change("7,865", "7,867", B, A)], []):
        assert run([row(C, "2026-11-04T00:00:00Z")], {tid: {"timeline": TIMELINE, "changes": changes}}
                   )["rows"][0]["verdict"] == "disagree", changes
    # No change in the window at all (HISTOR saw one digest): nothing says it was a counter.
    assert run([row(C, "2026-11-02T00:00:00Z")], {tid: {"timeline": TIMELINE, "changes": [counter]}}
               )["rows"][0]["verdict"] == "disagree"


def test_numbers_only_reads_histor_change_summaries():
    assert xc.numbers_only(_counter_change("1", "2", A, B))
    assert xc.numbers_only(_counter_change("7 865", "7 867", A, B))
    assert not xc.numbers_only(_counter_change("v1", "v2", A, B))
    assert not xc.numbers_only({"summary": {"added": [], "removed": [], "detail": "full", "modified": []}})
    assert not xc.numbers_only(None)


def test_a_counter_change_older_than_the_record_is_read_from_the_change_feed():
    tid = xc.target_id(NAME, URL)
    newer = [{"id": 900 - i, "from_toolset": B, "to_toolset": B, "observed_at": "2026-11-10T00:00:00Z", "summary": {}}
             for i in range(20)]
    older = {**_counter_change("7,865", "7,867", A, B), "id": 500}
    asked = []

    def fetch(url):
        asked.append(url)
        if "/api/v1/changes?" in url:
            assert f"watch={tid}" in url
            return {"changes": [older]} if "before=881" in url else {"changes": []}
        return {"timeline": TIMELINE, "changes": newer}

    report = xc.xcheck([row(C, "2026-11-04T00:00:00Z"), row(C, "2026-11-04T01:00:00Z")], fetch, HISTOR, 24)
    assert [r["verdict"] for r in report["rows"]] == ["differ_numbers_only", "differ_numbers_only"]
    assert sum("/api/v1/changes?" in u for u in asked) == 2      # one page and the empty end, kept for the next row


def test_a_server_histor_never_read_because_of_robots_txt_is_named_as_such():
    """mcpwatch, 2026-12-09: 96 of 896 rows had no HISTOR digest because the server's robots.txt disallows the path.
    They were counted with every other row HISTOR had no digest for; the report now says why."""
    tid = xc.target_id(NAME, URL)
    rule = ("https://example.org/robots.txt disallows /mcp for HISTOR: 'Disallow: /mcp' in the 'User-agent: *' group "
            "(RFC 9309). To let HISTOR read it, add 'User-agent: histor' with 'Allow: /mcp'.")
    blocked = {"server": {"lastStatus": "robots-disallowed", "lastDetail": rule}, "timeline": []}
    report = run([row(A, "2026-12-09T05:00:00Z")], {tid: blocked})
    only = report["rows"][0]
    assert only["verdict"] == "histor_robots" and only["robots"] == rule
    assert report["counts"]["histor_robots"] == 1 and report["counts"]["histor_no_digest"] == 0
    # A server HISTOR simply has not read yet stays histor_no_digest.
    unread = run([row(A, "2026-12-09T05:00:00Z")], {tid: {"server": {"lastStatus": None}, "timeline": []}})
    assert unread["rows"][0]["verdict"] == "histor_no_digest" and "robots" not in unread["rows"][0]


def test_a_read_from_before_a_log_switch_is_judged_against_the_predecessor():
    """Log v2 took over on 2026-12-20: its timeline starts then, and a peer's reads from before the switch were judged
    against nothing (CrawlCheck's feed on 2026-12-21: 46 disagreements, 40 of them reads before v2's first one)."""
    tid = xc.target_id(NAME, URL)
    pred_url = f"{HISTOR}/log/api/v1/servers/{tid}"
    after_switch = [{"from": "2026-11-05T00:00:00Z", "until": "2026-11-06T12:00:00Z", "toolSetDigest": B, "status": "ok"}]
    calls = []

    def fetch(url):
        calls.append(url)
        if url.startswith(pred_url):
            return {"timelineAt": url.split("at=")[1], "timeline": TIMELINE[:2]}
        return {"timeline": after_switch, "predecessor": {"origin": "histor.test/log", "record": pred_url}}

    report = xc.xcheck([row(A, "2026-11-02T00:00:00Z"), row(B, "2026-11-06T00:00:00Z")], fetch, HISTOR)
    assert [r["verdict"] for r in report["rows"]] == ["agree", "agree"]
    assert [u for u in calls if u.startswith(pred_url)] == [pred_url + "?at=2026-11-02T00%3A00%3A00Z"], \
        "the predecessor only for the read its own history does not reach"
    # Without the pointer, as before: the read before the log's first one has nothing to be judged against.
    report = xc.xcheck([row(A, "2026-11-02T00:00:00Z")], fetcher({tid: {"timeline": after_switch}}), HISTOR)
    assert report["rows"][0]["verdict"] == "histor_no_digest"
