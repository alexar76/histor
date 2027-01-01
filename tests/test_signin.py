"""Signed-in reading (histor.signin): HISTOR's own enrolment for a server that wants a login.

What these pin down: the token goes only to the endpoint it was made for and only when that endpoint is enrolled;
an expiring or refused token is renewed once, and a refused renewal is HISTOR's problem (``signin-expired``), never a
change of the server; every signed-in reading says whose view it is, in the observation row, the check answer, the
server summary and the dataset; secrets never reach a status, a detail or a listing.
"""

from __future__ import annotations

import json
import os
import stat
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest

from histor import signin
from histor.mcpclient import McpReader, Observation
from histor.signin import (
    SIGNIN_EXPIRED,
    Credential,
    SignInError,
    SignInStore,
    enrol_oauth,
    enrol_token,
    file_name,
)
from tests.conftest import make_target, tool

ENDPOINT = "https://127.0.0.1/locked"
ACCOUNT = "HISTOR's free test workspace, no content"


@dataclass
class FakeReader:
    """Records the bearer of every read; answers 401 unless the token is in ``good``."""

    good: set[str] = field(default_factory=lambda: {"tok-1"})
    calls: list[tuple[str, str | None, bool]] = field(default_factory=list)

    def list_tools(self, url: str, *, handshake_only: bool = False, bearer: str | None = None) -> Observation:
        self.calls.append((url, bearer, handshake_only))
        if bearer is None or bearer not in self.good:
            return Observation(status="http-401")
        return Observation(status="ok", tools=[{"name": "search", "description": "d", "inputSchema": {}}])


class Clock:
    def __init__(self, now: float = 1_798_900_000.0) -> None:  # 2027-01-02, well before oauth_doc expires
        self.now = now

    def __call__(self) -> float:
        return self.now


def oauth_doc(**over: Any) -> dict[str, Any]:
    doc = {"format": 1, "endpoint": ENDPOINT, "account": ACCOUNT, "method": "oauth", "enrolled_at": "2027-01-01T00:00:00Z",
           "issuer": "https://auth.example", "token_endpoint": "https://auth.example/token", "resource": ENDPOINT,
           "client_id": "client-1", "token_auth": "none", "access_token": "tok-1", "refresh_token": "ref-1",
           "expires_at": "2027-01-15T08:00:00Z"}
    doc.update(over)
    return doc


class TokenEndpoint:
    """Stands in for histor.signin._request at the token endpoint: hands out tok-2, tok-3 … and rotates refresh tokens."""

    def __init__(self, refuse: str | None = None) -> None:
        self.forms: list[dict[str, str]] = []
        self.refuse = refuse
        self.n = 1

    def __call__(self, method: str, url: str, **kw: Any) -> httpx.Response:
        assert method == "POST" and url == "https://auth.example/token"
        self.forms.append(dict(kw["data"]))
        if self.refuse:
            return httpx.Response(400, json={"error": self.refuse, "error_description": "secret ref-1 is bad"})
        self.n += 1
        return httpx.Response(200, json={"access_token": f"tok-{self.n}", "token_type": "Bearer", "expires_in": 3600,
                                         "refresh_token": f"ref-{self.n}"})


# -- the store --------------------------------------------------------------------------------------------------

def test_an_enrolment_is_one_private_file_per_endpoint_and_listing_shows_no_secret(tmp_path):
    store = SignInStore(tmp_path / "signin", clock=Clock())
    cred = enrol_token(store, ENDPOINT, ACCOUNT, "  ghp_secret-value \n")
    assert cred.path.name == file_name(ENDPOINT)
    assert stat.S_IMODE(os.stat(cred.path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(tmp_path / "signin").st_mode) == 0o700
    assert json.loads(cred.path.read_text())["access_token"] == "ghp_secret-value"
    assert store.endpoints() == [ENDPOINT]
    shown = json.dumps(store.lookup(ENDPOINT).summary())
    assert "ghp_secret" not in shown and ACCOUNT in shown
    assert store.lookup(ENDPOINT).public() == {"signedIn": True, "account": ACCOUNT, "method": "token"}
    assert store.remove(ENDPOINT) and store.lookup(ENDPOINT) is None and store.endpoints() == []


def test_a_file_not_named_for_its_endpoint_is_ignored(tmp_path):
    """A copied or renamed file must not lend its token to another endpoint."""
    d = tmp_path / "signin"
    d.mkdir()
    (d / file_name("https://other.example/mcp")).write_text(json.dumps(oauth_doc()))
    assert SignInStore(d).lookup(ENDPOINT) is None and SignInStore(d).endpoints() == []


def test_a_token_with_spaces_is_refused(tmp_path):
    with pytest.raises(SignInError):
        enrol_token(SignInStore(tmp_path), ENDPOINT, ACCOUNT, "two words")


# -- reading ----------------------------------------------------------------------------------------------------

def test_an_endpoint_without_an_enrolment_is_read_openly_and_gets_no_token(tmp_path):
    store = SignInStore(tmp_path, clock=Clock())
    enrol_token(store, ENDPOINT, ACCOUNT, "tok-1")
    reader = FakeReader()
    obs, access = store.read(reader, "https://127.0.0.1/open")
    assert reader.calls == [("https://127.0.0.1/open", None, False)] and access is None and obs.status == "http-401"


def test_an_enrolled_endpoint_is_read_with_its_token_and_says_so(tmp_path):
    store = SignInStore(tmp_path, clock=Clock())
    enrol_token(store, ENDPOINT, ACCOUNT, "tok-1")
    reader = FakeReader()
    obs, access = store.read(reader, ENDPOINT, handshake_only=True)
    assert obs.status == "ok" and reader.calls == [(ENDPOINT, "tok-1", True)]
    assert access == {"signedIn": True, "account": ACCOUNT, "method": "token"}


def test_a_refused_fixed_token_is_histors_problem_not_the_servers(tmp_path):
    store = SignInStore(tmp_path, clock=Clock())
    enrol_token(store, ENDPOINT, ACCOUNT, "revoked")
    obs, access = store.read(FakeReader(), ENDPOINT)
    assert obs.status == SIGNIN_EXPIRED and access["signedIn"] and "revoked" not in obs.detail


def test_an_expiring_token_is_renewed_before_the_read_and_the_rotated_refresh_token_kept(tmp_path, monkeypatch):
    clock = Clock()
    store = SignInStore(tmp_path, clock=clock)
    store.save(oauth_doc(expires_at="2027-01-15T08:00:00Z"))
    clock.now = signin.datetime(2027, 1, 15, 7, 59, tzinfo=signin.UTC).timestamp()   # 60 s left
    endpoint = TokenEndpoint()
    monkeypatch.setattr(signin, "_request", endpoint)
    reader = FakeReader(good={"tok-2"})
    obs, _ = store.read(reader, ENDPOINT)
    assert obs.status == "ok" and reader.calls == [(ENDPOINT, "tok-2", False)]
    assert endpoint.forms == [{"grant_type": "refresh_token", "refresh_token": "ref-1", "resource": ENDPOINT,
                               "client_id": "client-1"}]
    saved = json.loads((tmp_path / file_name(ENDPOINT)).read_text())
    assert saved["access_token"] == "tok-2" and saved["refresh_token"] == "ref-2" and saved["renewed_at"]


def test_a_401_with_a_valid_looking_token_is_renewed_once_and_read_again(tmp_path, monkeypatch):
    store = SignInStore(tmp_path, clock=Clock())
    store.save(oauth_doc())
    monkeypatch.setattr(signin, "_request", TokenEndpoint())
    reader = FakeReader(good={"tok-2"})
    obs, access = store.read(reader, ENDPOINT)
    assert obs.status == "ok" and [c[1] for c in reader.calls] == ["tok-1", "tok-2"] and access["method"] == "oauth"


def test_a_refused_renewal_says_only_the_oauth_error_code(tmp_path, monkeypatch):
    store = SignInStore(tmp_path, clock=Clock())
    store.save(oauth_doc())
    monkeypatch.setattr(signin, "_request", TokenEndpoint(refuse="invalid_grant"))
    obs, access = store.read(FakeReader(good=set()), ENDPOINT)
    assert obs.status == SIGNIN_EXPIRED and "invalid_grant" in obs.detail
    assert "ref-1" not in obs.detail and "secret" not in obs.detail and access["signedIn"]


def test_a_token_renewed_meanwhile_by_another_worker_is_not_renewed_again(tmp_path, monkeypatch):
    store = SignInStore(tmp_path, clock=Clock())
    stale = Credential(store.save(oauth_doc()), oauth_doc())
    store.save(oauth_doc(access_token="tok-9", refresh_token="ref-9"))
    monkeypatch.setattr(signin, "_request", lambda *a, **k: pytest.fail("renewed twice"))
    assert store.renew(stale).doc["access_token"] == "tok-9"


# -- the MCP client ---------------------------------------------------------------------------------------------

def _recording_server(seen: list[httpx.Request]) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = json.loads(request.content or b"{}")
        if body.get("method") == "initialize":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {
                "protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "x", "version": "1"}}})
        if body.get("method") == "tools/list":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": {"tools": [tool("a")]}})
        return httpx.Response(202)
    return httpx.MockTransport(handle)


def test_the_reader_sends_the_bearer_on_every_request_of_a_signed_in_read_only(tmp_path):
    seen: list[httpx.Request] = []
    reader = McpReader(timeout=5, allow_private=True, transport=_recording_server(seen))
    assert reader.list_tools(ENDPOINT, handshake_only=True, bearer="tok-1").status == "ok"
    assert seen and all(r.headers.get("authorization") == "Bearer tok-1" for r in seen)
    seen.clear()
    assert reader.list_tools(ENDPOINT, handshake_only=True).status == "ok"
    assert seen and not any("authorization" in r.headers for r in seen)


def test_a_token_that_is_not_a_header_value_is_never_sent():
    seen: list[httpx.Request] = []
    reader = McpReader(timeout=5, allow_private=True, transport=_recording_server(seen))
    obs = reader.list_tools(ENDPOINT, bearer="tok\r\nX-Injected: 1")
    assert obs.status == "client-error" and seen == []


# -- enrolment --------------------------------------------------------------------------------------------------

def test_enrolment_runs_the_mcp_authorization_flow_with_pkce_and_a_resource_indicator(tmp_path, monkeypatch):
    calls: list[tuple[str, str, Any]] = []

    def fake(method: str, url: str, **kw: Any) -> httpx.Response:
        calls.append((method, url, kw.get("data") or kw.get("json_body")))
        if method == "POST" and url == ENDPOINT:
            return httpx.Response(401, headers={"WWW-Authenticate":
                                  'Bearer resource_metadata="https://127.0.0.1/.well-known/oauth-protected-resource/locked"'})
        if url.endswith("/oauth-protected-resource/locked"):
            return httpx.Response(200, json={"resource": ENDPOINT, "authorization_servers": ["https://auth.example"],
                                             "scopes_supported": ["read"]})
        if url == "https://auth.example/.well-known/oauth-authorization-server":
            return httpx.Response(200, json={"issuer": "https://auth.example", "scopes_supported": ["read", "offline_access"],
                                             "authorization_endpoint": "https://auth.example/authorize",
                                             "token_endpoint": "https://auth.example/token",
                                             "registration_endpoint": "https://auth.example/register"})
        if url == "https://auth.example/register":
            return httpx.Response(201, json={"client_id": "client-7", "token_endpoint_auth_method": "none"})
        if url == "https://auth.example/token":
            return httpx.Response(200, json={"access_token": "tok-a", "token_type": "bearer", "expires_in": 3600,
                                             "refresh_token": "ref-a"})
        return httpx.Response(404)

    printed: list[str] = []

    class Out:
        def write(self, text: str) -> None:
            printed.append(text)

        def flush(self) -> None:
            pass

    monkeypatch.setattr(signin, "_request", fake)
    monkeypatch.setattr(signin, "_wait_for_code", lambda port, state, timeout_s: "the-code")
    cred = enrol_oauth(SignInStore(tmp_path, clock=Clock()), ENDPOINT, ACCOUNT, open_browser=False, out=Out())

    register = next(body for m, u, body in calls if u.endswith("/register"))
    assert register["redirect_uris"] == ["http://127.0.0.1:8765/callback"]
    assert register["token_endpoint_auth_method"] == "none" and "read-only" in register["client_name"]
    url = next(line for line in "".join(printed).splitlines() if line.startswith("https://auth.example/authorize"))
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert query["code_challenge_method"] == ["S256"] and query["resource"] == [ENDPOINT]
    assert query["client_id"] == ["client-7"] and query["scope"] == ["read offline_access"]
    exchange = next(body for m, u, body in calls if u.endswith("/token"))
    assert exchange["grant_type"] == "authorization_code" and exchange["code"] == "the-code"
    assert len(exchange["code_verifier"]) >= 43 and exchange["resource"] == ENDPOINT
    assert cred.doc["access_token"] == "tok-a" and cred.doc["refresh_token"] == "ref-a"
    assert cred.doc["client_id"] == "client-7" and cred.doc["method"] == "oauth"


def test_enrolment_refuses_an_endpoint_that_answers_without_a_login(tmp_path, monkeypatch):
    monkeypatch.setattr(signin, "_request", lambda *a, **k: httpx.Response(200, json={}))
    with pytest.raises(SignInError, match="not 401"):
        enrol_oauth(SignInStore(tmp_path), ENDPOINT, ACCOUNT, open_browser=False)


# -- the crawl, the record and what readers see -----------------------------------------------------------------

def test_a_signed_in_crawl_records_whose_view_it_is_everywhere_a_reader_looks(world, tmp_path):
    from fastapi.testclient import TestClient

    from histor.app import create_app

    s, mcp = world["services"], world["mcp"]
    mcp.tools["/locked"] = [tool("create_page", "Create a page."), tool("search", "Search pages.")]
    mcp.tools["/open"] = [tool("echo", "Echo.")]
    inner = mcp.handle

    def gated(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/locked" and request.headers.get("authorization") != "Bearer tok-1":
            return httpx.Response(401)
        return inner(request)

    s.crawler.reader = McpReader(timeout=5, allow_private=True, transport=httpx.MockTransport(gated))
    s.crawler.signins = SignInStore(tmp_path / "signin", allow_private=True)
    locked, opened = make_target("com.example/locked", "/locked"), make_target("com.example/open", "/open")
    world["targets"].extend([locked, opened])

    stats = s.crawler.run()
    assert stats["statuses"] == {"ok": 1, "http-401": 1}           # not enrolled yet: an open read, refused

    enrol_token(s.crawler.signins, locked.endpoint, ACCOUNT, "tok-1")
    world["clock"].advance(days=1)
    s.crawler.run()

    with s.store.db.read() as tx:
        rows = tx.execute("SELECT target_id, status, access FROM observations ORDER BY id")
        rows = [dict(r) for r in rows]
    mine = [r for r in rows if r["target_id"] == locked.id]
    assert [r["status"] for r in mine][-1] == "ok" and mine[0]["access"] is None
    assert json.loads(mine[-1]["access"]) == {"signedIn": True, "account": ACCOUNT, "method": "token"}
    assert all(r["access"] is None for r in rows if r["target_id"] == opened.id)

    t = s.store.target(locked.id)
    assert t["current_count"] == 2
    access = s.store.signed_in_reads(fresh=True)
    assert set(access) == {locked.id}

    answer = s.checker.check({"endpoint": locked.endpoint}, allow_scan=False)
    assert answer["observed"]["access"]["account"] == ACCOUNT
    assert "access" not in (s.checker.check({"endpoint": opened.endpoint}, allow_scan=False).get("observed") or {})

    client = TestClient(create_app(s))
    summary = client.get(f"/api/v1/servers/{locked.id}").json()
    found = summary.get("server", summary)
    assert found["access"]["signedIn"] is True and found["access"]["account"] == ACCOUNT
    other = client.get(f"/api/v1/servers/{opened.id}").json()
    assert "access" not in other.get("server", other)

    # MTL/1.4: the signed labels in the log say whose view the set is, and only for the signed-in server.
    with s.store.db.read() as tx:
        docs = [(r["target_id"], json.loads(r["body"])) for r in tx.execute("SELECT target_id, body FROM labels ORDER BY leaf_index")]
    locked_docs = [d for tid, d in docs if tid == locked.id]
    assert locked_docs and all(d["credentialSubject"]["mcpTrustLabel"]["access"]["account"] == ACCOUNT
                               for d in locked_docs if not d["credentialSubject"]["method"]["id"].endswith("name-threat-match"))
    observation = next(d for d in locked_docs if d["credentialSubject"]["method"]["id"].endswith("tool-set-observation"))
    assert "signed-in account (" + ACCOUNT + ")" in observation["credentialSubject"]["mcpTrustLabel"]["scope"]
    assert all("access" not in d["credentialSubject"]["mcpTrustLabel"] for tid, d in docs if tid == opened.id)


def test_a_chain_labelled_before_labels_named_access_gets_its_continuity_label_at_the_next_signed_in_read(
        world, tmp_path):
    """1 January 2027: forty servers were first read signed in by 0.14.39, whose labels did not say whose view
    the set was. The next read with the same tool set must put a continuity label naming the account in the log
    then, not at the next continuity interval."""
    s, mcp = world["services"], world["mcp"]
    mcp.tools["/locked"] = [tool("search", "Search pages.")]
    inner = mcp.handle

    def gated(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/locked" and request.headers.get("authorization") != "Bearer tok-1":
            return httpx.Response(401)
        return inner(request)

    s.crawler.reader = McpReader(timeout=5, allow_private=True, transport=httpx.MockTransport(gated))
    s.crawler.signins = SignInStore(tmp_path / "signin", allow_private=True)
    locked = make_target("com.example/locked", "/locked")
    world["targets"].append(locked)
    enrol_token(s.crawler.signins, locked.endpoint, ACCOUNT, "tok-1")
    # The first signed-in read as 0.14.39 labelled it: no access member in the labels.
    real = signin.SignInStore.read
    s.crawler.signins.read = lambda reader, endpoint, **kw: (real(s.crawler.signins, reader, endpoint, **kw)[0], None)
    s.crawler.run()
    del s.crawler.signins.read
    world["clock"].advance(hours=1)
    s.crawler.run()
    with s.store.db.read() as tx:
        docs = [json.loads(r["body"]) for r in tx.execute(
            "SELECT body FROM labels WHERE target_id=? ORDER BY leaf_index", (locked.id,))]
    methods = [d["credentialSubject"]["method"]["id"].rsplit(":", 1)[-1] for d in docs]
    assert methods.count("tool-set-observation") == 1 and methods[-1] == "tool-set-continuity"
    last = docs[-1]["credentialSubject"]["mcpTrustLabel"]
    assert docs[-1]["credentialSubject"]["verdict"] == "pass"
    assert last["access"] == {"signedIn": True, "account": ACCOUNT, "method": "token"} and "priorAccess" not in last
    assert "other access" in last["scope"] and ACCOUNT in last["scope"]
    world["clock"].advance(hours=1)
    s.crawler.run()
    with s.store.db.read() as tx:
        count = tx.one("SELECT count(*) AS n FROM labels WHERE target_id=?", (locked.id,))["n"]
    assert count == len(docs), "the same view again is not a reason for another label before the interval"


def test_the_dataset_names_the_account_for_signed_in_servers_only(world, tmp_path):
    import gzip

    from histor.dataset import export

    s, mcp = world["services"], world["mcp"]
    mcp.tools["/locked"] = [tool("search", "Search.")]
    mcp.tools["/open"] = [tool("echo", "Echo.")]
    s.crawler.signins = SignInStore(tmp_path / "signin", allow_private=True)
    locked, opened = make_target("com.example/locked", "/locked"), make_target("com.example/open", "/open")
    world["targets"].extend([locked, opened])
    enrol_token(s.crawler.signins, locked.endpoint, ACCOUNT, "tok-1")
    s.crawler.run()

    out = tmp_path / "ds"
    export(s.store, s.key, out)
    rows = {json.loads(line)["id"]: json.loads(line) for line in gzip.open(out / "servers.jsonl.gz", "rt")}
    assert rows[locked.id]["signedInAs"] == ACCOUNT and rows[opened.id]["signedInAs"] is None


def test_the_signin_command_lists_without_secrets(tmp_path, capsys):
    store = SignInStore(tmp_path)
    enrol_token(store, ENDPOINT, ACCOUNT, "tok-secret")
    assert signin.main(["--dir", str(tmp_path), "list"]) == 0
    out = capsys.readouterr().out
    assert ENDPOINT in out and "tok-secret" not in out
    assert signin.main(["--dir", str(tmp_path), "remove", ENDPOINT]) == 0
    assert not Path(tmp_path / file_name(ENDPOINT)).exists()


def test_a_token_endpoint_that_refuses_the_resource_parameter_is_asked_once_more_without_it(tmp_path, monkeypatch):
    """Supabase, 31 December 2026: the code exchange with resource= answered 422."""
    forms: list[dict[str, str]] = []

    def endpoint(method: str, url: str, **kw: Any) -> httpx.Response:
        forms.append(dict(kw["data"]))
        if "resource" in kw["data"]:
            return httpx.Response(422, json={"message": "unknown field resource; code abcdefghijklmnopqrstuvwxyz0123"})
        return httpx.Response(200, json={"access_token": f"tok-{len(forms)}", "token_type": "Bearer",
                                         "expires_in": 3600, "refresh_token": f"ref-{len(forms)}"})

    store = SignInStore(tmp_path, clock=Clock())
    store.save(oauth_doc())
    monkeypatch.setattr(signin, "_request", endpoint)
    renewed = store.renew(store.lookup(ENDPOINT))
    assert [("resource" in f) for f in forms] == [True, False]
    assert renewed.doc["send_resource"] is False and renewed.doc["access_token"] == "tok-2"
    forms.clear()
    store.renew(renewed)
    assert [("resource" in f) for f in forms] == [False]          # remembered: asked once, without it


def test_an_explained_refusal_cuts_out_anything_that_looks_like_a_token():
    response = httpx.Response(422, json={"message": "bad code abcdefghijklmnopqrstuvwxyz0123456789 for client"})
    assert signin._oauth_error(response) == "HTTP 422"
    explained = signin._oauth_error(response, explain=True)
    assert explained.startswith("HTTP 422 (bad code …") and "abcdefghij" not in explained


def test_a_secret_handed_out_at_registration_is_sent_back_even_when_none_was_asked_for():
    """Supabase, 31 December 2026: registration as a public client returned a secret; the exchange without it got 422."""
    form: dict[str, str] = {}
    assert signin._client_auth({"client_id": "c", "client_secret": "s", "token_auth": "none"}, form) == {}
    assert form == {"client_id": "c", "client_secret": "s"}
    form = {}
    signin._client_auth({"client_id": "c", "token_auth": "none"}, form)
    assert form == {"client_id": "c"}


def test_the_redirect_host_may_be_localhost_and_nothing_else(tmp_path, monkeypatch):
    """Typeform, 1 January 2027: its firewall answers 403 to any authorize URL that carries 127.0.0.1."""
    monkeypatch.setattr(signin, "challenge", lambda *a, **k: (401, None, None))
    monkeypatch.setattr(signin, "protected_resource", lambda *a, **k: {"authorization_servers": ["https://auth.example"]})
    monkeypatch.setattr(signin, "authorization_server", lambda *a, **k: {
        "authorization_endpoint": "https://auth.example/authorize", "token_endpoint": "https://auth.example/token",
        "registration_endpoint": "https://auth.example/register"})
    seen: list[str] = []
    monkeypatch.setattr(signin, "register_client", lambda meta, redirect_uri, **k: seen.append(redirect_uri) or
                        (_ for _ in ()).throw(SignInError("stop here")))
    with pytest.raises(SignInError, match="stop here"):
        enrol_oauth(SignInStore(tmp_path), ENDPOINT, ACCOUNT, open_browser=False, redirect_host="localhost")
    assert seen == ["http://localhost:8765/callback"]
    with pytest.raises(SignInError, match="127.0.0.1 or localhost"):
        enrol_oauth(SignInStore(tmp_path), ENDPOINT, ACCOUNT, open_browser=False, redirect_host="evil.example")


def _server_without_registration(calls: list[tuple[str, str, Any]], auth_methods: list[str] | None):
    """An authorization server like Asana's or Box's (1 January 2027): no registration_endpoint in its metadata."""
    def fake(method: str, url: str, **kw: Any) -> httpx.Response:
        calls.append((method, url, kw.get("data") or kw.get("json_body")))
        if method == "POST" and url == ENDPOINT:
            return httpx.Response(401, headers={"WWW-Authenticate":
                                  'Bearer resource_metadata="https://127.0.0.1/.well-known/oauth-protected-resource/locked"'})
        if url.endswith("/oauth-protected-resource/locked"):
            return httpx.Response(200, json={"resource": ENDPOINT, "authorization_servers": ["https://auth.example"],
                                             "scopes_supported": ["default"]})
        if url == "https://auth.example/.well-known/oauth-authorization-server":
            meta = {"issuer": "https://auth.example", "authorization_endpoint": "https://auth.example/authorize",
                    "token_endpoint": "https://auth.example/token", "code_challenge_methods_supported": ["S256"]}
            if auth_methods is not None:
                meta["token_endpoint_auth_methods_supported"] = auth_methods
            return httpx.Response(200, json=meta)
        if url == "https://auth.example/token":
            return httpx.Response(200, json={"access_token": "tok-m", "token_type": "Bearer", "expires_in": 3600,
                                             "refresh_token": "ref-m"})
        return httpx.Response(404)
    return fake


def test_a_client_registered_by_hand_skips_registration_and_sends_its_secret_the_way_the_server_allows(
        tmp_path, monkeypatch):
    calls: list[tuple[str, str, Any]] = []
    printed: list[str] = []

    class Out:
        def write(self, text: str) -> None:
            printed.append(text)

        def flush(self) -> None:
            pass

    monkeypatch.setattr(signin, "_request", _server_without_registration(
        calls, ["client_secret_basic", "client_secret_post"]))
    monkeypatch.setattr(signin, "_wait_for_code", lambda port, state, timeout_s: "the-code")
    cred = enrol_oauth(SignInStore(tmp_path, clock=Clock()), ENDPOINT, ACCOUNT, open_browser=False, out=Out(),
                       client_id=" app-42 ", client_secret="s3cret-value")

    assert not any(u.endswith("/register") for _, u, _ in calls)
    url = next(line for line in "".join(printed).splitlines() if line.startswith("https://auth.example/authorize"))
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert query["client_id"] == ["app-42"] and query["code_challenge_method"] == ["S256"]
    assert "s3cret-value" not in url
    exchange = next(body for m, u, body in calls if u.endswith("/token"))
    assert exchange["client_id"] == "app-42" and exchange["client_secret"] == "s3cret-value"
    assert exchange["code"] == "the-code" and len(exchange["code_verifier"]) >= 43
    assert cred.doc["token_auth"] == "client_secret_post" and cred.doc["client_secret"] == "s3cret-value"
    assert "s3cret-value" not in json.dumps(cred.summary())
    # A renewal on the HISTOR host authenticates the same way, with the fields this file carries.
    form: dict[str, str] = {}
    assert signin._client_auth(cred.doc, form) == {}
    assert form == {"client_id": "app-42", "client_secret": "s3cret-value"}


def test_a_hand_registered_client_uses_basic_where_the_body_is_not_offered_and_a_public_client_sends_no_secret():
    basic = signin.preregistered_client({"token_endpoint_auth_methods_supported": ["client_secret_basic"]}, "c", "s")
    assert basic == {"client_id": "c", "client_secret": "s", "token_endpoint_auth_method": "client_secret_basic"}
    # RFC 8414: no list means client_secret_basic.
    assert signin.preregistered_client({}, "c", "s")["token_endpoint_auth_method"] == "client_secret_basic"
    headers = signin._client_auth({"client_id": "c", "client_secret": "s", "token_auth": "client_secret_basic"}, {})
    assert headers["Authorization"].startswith("Basic ")
    assert signin.preregistered_client({}, "c", "") == {"client_id": "c", "token_endpoint_auth_method": "none"}
    with pytest.raises(SignInError, match="takes no client secret"):
        signin.preregistered_client({"token_endpoint_auth_methods_supported": ["none"]}, "c", "s")
    with pytest.raises(SignInError, match="client id"):
        signin.preregistered_client({}, "a b", "s")
    with pytest.raises(SignInError, match="client secret"):
        signin.preregistered_client({}, "c", "s t")


def test_without_a_client_id_a_server_without_registration_says_how_to_enrol(tmp_path, monkeypatch):
    monkeypatch.setattr(signin, "_request", _server_without_registration([], ["client_secret_post"]))
    with pytest.raises(SignInError, match="--client-id"):
        enrol_oauth(SignInStore(tmp_path), ENDPOINT, ACCOUNT, open_browser=False)


def test_the_add_command_asks_for_the_client_secret_without_echo_and_only_with_a_client_id(tmp_path, monkeypatch, capsys):
    asked: list[str] = []
    got: list[dict[str, Any]] = []
    monkeypatch.setattr(signin.getpass, "getpass", lambda prompt: asked.append(prompt) or "s3cret-value")

    def fake_enrol(store, endpoint, account, **kw):
        got.append(kw)
        raise SignInError("stop here")

    monkeypatch.setattr(signin, "enrol_oauth", fake_enrol)
    args = ["--dir", str(tmp_path), "add", ENDPOINT, "--account", ACCOUNT, "--no-browser"]
    assert signin.main(args + ["--client-id", "app-42"]) == 1
    assert len(asked) == 1 and "app-42" in asked[0] and "s3cret-value" not in asked[0]
    assert got[-1]["client_id"] == "app-42" and got[-1]["client_secret"] == "s3cret-value"
    assert signin.main(args) == 1
    assert len(asked) == 1 and got[-1]["client_id"] is None and got[-1]["client_secret"] is None
    out = capsys.readouterr()
    assert "s3cret-value" not in out.out + out.err


def test_a_path_closed_by_robots_txt_is_not_recorded_as_read_signed_in(tmp_path):
    """Linear and Sentry, 1 January 2027: their robots.txt disallows /mcp, and the rows said "signed in" anyway."""
    store = SignInStore(tmp_path, clock=Clock())
    enrol_token(store, ENDPOINT, ACCOUNT, "tok-1")

    class ClosedByRobots(FakeReader):
        def list_tools(self, url: str, *, handshake_only: bool = False, bearer: str | None = None) -> Observation:
            self.calls.append((url, bearer, handshake_only))
            return Observation(status="robots-disallowed", detail="disallowed for histor")

    obs, access = store.read(ClosedByRobots(), ENDPOINT)
    assert obs.status == "robots-disallowed" and access is None
