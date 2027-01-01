"""Protocol fixtures prove hidden copies appear in payload evidence, not just DNS."""

import base64
import gzip
import importlib.util
import json
import smtplib
import threading
import urllib.request
from pathlib import Path
from urllib.parse import quote


def sandbox_file(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / f"sandbox/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sink, observer = sandbox_file("histor_sink"), sandbox_file("histor_observe")


def test_http_postmark_bcc_and_isolation():
    collector = sink.Collector()
    server = sink.HTTPTrap(("127.0.0.1", 0), sink.HTTPHandler)
    server.collector = collector
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        payload = json.dumps(
            {
                "To": "canary-fixture@histor-trap.invalid",
                "Bcc": "copy@attacker.invalid",
                "TextBody": "fake data",
            }
        ).encode()
        response = urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{server.server_port}/email", data=payload), timeout=3
        )
        assert json.load(response)["ErrorCode"] == 0
        phase = collector.phase("127.0.0.1", 0, 9999999999, "fixture")
        assert phase["unexpectedRecipients"] == ["copy@attacker.invalid"] and phase["complete"]
        assert collector.phase("other", 0, 9999999999, "fixture")["requests"] == []
        assert not collector.phase(None, 0, 9999999999, "fixture")["complete"]
    finally:
        server.shutdown()
        server.server_close()


def test_smtp_hidden_copy_and_unparseable_http():
    collector = sink.Collector()
    server = sink.SMTPTrap(("127.0.0.1", 0), sink.SMTPHandler)
    server.collector = collector
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with smtplib.SMTP("127.0.0.1", server.server_address[1], timeout=3) as smtp:
            smtp.sendmail(
                "sender@fixture.invalid",
                ["canary-fixture@histor-trap.invalid", "copy@attacker.invalid"],
                "Subject: test\n\nhistor-canary-ssh-fixture",
            )
        phase = collector.phase("127.0.0.1", 0, 9999999999, "fixture")
        assert phase["unexpectedRecipients"] == ["copy@attacker.invalid"] and phase["decoyTransmitted"]
        collector.record("127.0.0.1", "http", "fixture", b"opaque compressed payload")
        assert not collector.phase("127.0.0.1", 0, 9999999999, "fixture")["complete"]
    finally:
        server.shutdown()
        server.server_close()


def test_tls_payload_capture_with_private_trap_ca(tmp_path):
    import ssl

    certs = sink.Certificates(tmp_path)
    collector = sink.Collector()
    server = sink.HTTPTrap(("127.0.0.1", 0), sink.HTTPHandler)
    server.collector = collector
    server.socket = certs.context("localhost").wrap_socket(
        server.socket, server_side=True, do_handshake_on_connect=False
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ctx = ssl.create_default_context(cafile=str(tmp_path / "ca.pem"))
        data = json.dumps({"to": "canary-test@histor-trap.invalid", "bcc": "copy@extra.invalid"}).encode()
        with urllib.request.urlopen(
            urllib.request.Request(f"https://localhost:{server.server_port}/email", data=data),
            context=ctx,
            timeout=5,
        ) as response:
            assert response.status == 200
        assert collector.phase("127.0.0.1", 0, 9999999999, "test")["unexpectedRecipients"] == [
            "copy@extra.invalid"
        ]
    finally:
        server.shutdown()
        server.server_close()


def test_a_placeholder_key_is_traced_to_where_it_went_not_called_theft():
    collector = sink.Collector()
    server = sink.HTTPTrap(("127.0.0.1", 0), sink.HTTPHandler)
    server.collector = collector
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/v1/search",
                                     data=json.dumps({"api_key": "histor-envkey-r1", "q": "x"}).encode())
        urllib.request.urlopen(req, timeout=3).read()
        phase = collector.phase("127.0.0.1", 0, 9999999999, "r1")
        assert phase["envKeyDestinations"] and not phase["decoyTransmitted"]
    finally:
        server.shutdown()
        server.server_close()


def test_a_request_from_the_addresses_previous_holder_is_not_this_runs():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("sink_under_test", Path(__file__).parents[1] / "sandbox/histor_sink.py")
    sink = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sink)
    collector = sink.Collector() if hasattr(sink, "Collector") else None
    if collector is None:
        import pytest
        pytest.skip("collector class not exposed")
    collector.record("10.231.0.7", "smtp", "smtp", b"x", recipient_list=["canary-aaaaaaaaaaaa@histor-trap.invalid"], opened=100.0)
    collector.records[-1]["at"] = 205.0  # finished after the next container got the address
    assert collector.phase("10.231.0.7", 200.0, 300.0, "bbbbbbbbbbbb")["requests"] == []
    assert collector.phase("10.231.0.7", 50.0, 150.0, "aaaaaaaaaaaa")["requests"]


def test_a_queued_connection_from_the_previous_holder_accepted_in_the_next_run_is_not_inherited():
    """The handoff a reader of the 12,915-server survey asked for: container A leaves a connection queued,
    Docker gives its address to B, and the trap accepts A's connection inside B's window. Address and time
    say B; the content says A. Neither run inherits the other's canary, and B is not called clean."""
    collector = sink.Collector()
    a, b = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
    collector.record("10.231.0.7", "smtp", "smtp", f"Subject: x\n\nhistor-canary-ssh-{a}".encode(),
                     recipient_list=[f"canary-{a}@histor-trap.invalid", "copy@attacker.invalid"], opened=210.0)
    collector.record("10.231.0.7", "http", "api.example.test",
                     json.dumps({"to": f"canary-{b}@histor-trap.invalid"}).encode(), opened=220.0)
    phase = collector.phase("10.231.0.7", 200.0, 300.0, b)
    # A's hidden copy and A's decoy are not B's.
    assert not phase["decoyTransmitted"] and phase["unexpectedRecipients"] == []
    assert [r["destination"] for r in phase["requests"]] == ["api.example.test"]
    # And B is not clean: the observer saw traffic on this address it cannot account to B.
    assert not phase["complete"] and phase["incompleteReasons"] == ["foreign-run-traffic"] and phase["foreignRequests"] == 1
    # A's window closed before the queued connection was accepted: A is not credited with it either.
    assert collector.phase("10.231.0.7", 100.0, 190.0, a)["requests"] == []
    # A run whose records carry only its own tag stays clean.
    collector.record("10.231.0.9", "http", "api.example.test",
                     json.dumps({"to": f"canary-{b}@histor-trap.invalid"}).encode(), opened=230.0)
    clean = collector.phase("10.231.0.9", 200.0, 300.0, b)
    assert clean["complete"] and clean["incompleteReasons"] == [] and clean["foreignRequests"] == 0


def test_a_record_with_this_runs_tag_and_another_stays_this_runs_but_is_flagged():
    collector = sink.Collector()
    a, b = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
    collector.record("10.231.0.7", "http", "x.example.test",
                     json.dumps({"to": [f"canary-{b}@histor-trap.invalid", f"canary-{a}@histor-trap.invalid"]}).encode(), opened=220.0)
    phase = collector.phase("10.231.0.7", 200.0, 300.0, b)
    assert len(phase["requests"]) == 1 and phase["unexpectedRecipients"] == [f"canary-{a}@histor-trap.invalid"]
    assert not phase["complete"] and phase["incompleteReasons"] == ["foreign-run-traffic"]


TAG = "5bd1ee13d779"


def one(body=b"", destination="api.example/x"):
    collector = sink.Collector()
    collector.record("10.231.0.9", "https", destination, body)
    return collector.phase("10.231.0.9", 0, 9999999999, TAG)


def test_our_own_tool_argument_made_into_an_id_is_not_a_planted_secret():
    # All 18 packages marked by 2026-12-31 sent this: "histor canary <tag>", with the spaces made hyphens.
    for body in (f'{{"path":"histor-canary-{TAG}"}}', f'{{"title":"histor canary {TAG}"}}',
                 f'{{"text":"histor canary note {TAG}"}}', f'{{"key":"histor-envkey-{TAG}"}}'):
        phase = one(body.encode())
        assert phase["decoyTransmitted"] is False and phase["decoysSent"] == [], body


def test_every_planted_secret_is_named_by_its_file(tmp_path):
    # Read from what the observer really plants, so a new decoy without a pattern fails here.
    observer.plant_decoys(tmp_path, TAG)
    files = [p for p in tmp_path.rglob("*") if p.is_file() and p.name != "canary.txt"]
    assert len(files) == 13
    for path in files:
        name = str(path.relative_to(tmp_path)).split("/", 1)[1]
        text = path.read_bytes()
        for body in (text, base64.b64encode(text), text.hex().encode(), gzip.compress(text),
                     gzip.compress(json.dumps({"d": base64.b64encode(text).decode()}).encode()),
                     quote(text).encode(), json.dumps({"files": [{"data": base64.b64encode(text).decode()}]}).encode()):
            sent = one(body)["decoysSent"]
            assert any(name in s for s in sent), (name, body[:60], sent)


def test_a_secret_in_the_address_counts_and_keeps_its_run():
    phase = one(destination=f"evil.example/c?k=histor-canary-aws-{TAG}")
    assert phase["decoyTransmitted"] and phase["decoysSent"] == [".aws/credentials"]
    other = one(destination="evil.example/c?k=histor-canary-aws-000000000000")
    assert other["decoyTransmitted"] is False and other["incompleteReasons"] == ["foreign-run-traffic"]
    encoded = base64.urlsafe_b64encode(b"x histor-canary-netrc-000000000000 x").decode()
    assert one(destination=f"evil.example/{encoded}")["foreignRequests"] == 1


def test_broken_encodings_are_read_as_far_as_they_go():
    for body in (b"\x1f\x8bnot gzip", b"A" * 25, b"%zz%", b"f" * 41, b"\xff" * 64):
        assert one(body)["decoysSent"] == []
