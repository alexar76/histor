"""Signed-in reading: HISTOR reads ``tools/list`` of a server that wants a login, with its own account.

About one remote endpoint in five in the MCP Registry answers 401: GitHub, Notion, Linear, Stripe, Sentry and most
servers of companies people actually connect (HISTOR audit, 31 December 2026). An open read never sees their tools,
and those are the servers where a silent change of a tool's description matters most, because they hold write access
to code, documents and payments. For a few of them HISTOR now holds its own account, made for this purpose and holding
no data, and reads them the way any signed-in client does: ``initialize`` and ``tools/list``, never a tool call.

What a reading signed in means, and what it does not:

* the tools are the ones that server lists to HISTOR's account. Another account (another plan, other permissions)
  may see more or fewer; every such reading says so (``access`` on the observation, the check answer and the page);
* the account is HISTOR's own. No person's token is ever used, and nothing a user sends HISTOR is kept for this;
* the credential lives in one file per endpoint, in a directory only the operator can read (``HISTOR_SIGNIN_DIR``),
  and is sent only to the endpoint it was made for (redirects are never followed) and to that server's token
  endpoint when it has to be renewed.

The owner of the accounts enrols each endpoint once, from a machine with a browser::

    python -m histor signin add https://mcp.notion.com/mcp --account "HISTOR's free Notion workspace, no pages"

which runs the MCP authorization flow (RFC 9728 protected-resource metadata, RFC 8414 server metadata, RFC 7591
dynamic client registration, authorization code with PKCE S256, RFC 8707 resource indicator); ``--client-id`` uses a
client registered by hand instead, for servers without dynamic registration (its secret is asked for without echo).
For a server that takes a fixed token (a GitHub token with no repository access, a Stripe restricted test key)::

    python -m histor signin token https://api.githubcopilot.com/mcp/ --account "..."

and copies the directory to the HISTOR host. ``list`` shows what is enrolled (never a secret), ``check`` reads one
endpoint signed in and prints its tool names, ``remove`` deletes an enrolment.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import fcntl
import getpass
import hashlib
import http.server
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.parse
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from histor.mcpclient import USER_AGENT, McpReader, Observation
from histor.netguard import BlockedAddress, UnresolvedHost, resolve_public
from histor.robots import DISALLOWED as ROBOTS_DISALLOWED
from histor.robots import UNREACHABLE_STATUS as ROBOTS_UNREACHABLE
from histor.tls import client_context

FORMAT = 1
# Statuses of a signed-in read that HISTOR's side has to mend; the server is not to blame.
SIGNIN_EXPIRED = "signin-expired"
# Renew this long before the access token runs out, so a read never starts with a token about to expire.
RENEW_EARLY_S = 120
MAX_META_BYTES = 64 * 1024
CLIENT_NAME = "HISTOR (read-only: initialize + tools/list)"
CLIENT_URI = "https://histor.modelmarket.dev/#crawler"
_ERROR_CODE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_RESOURCE_METADATA = re.compile(r'resource_metadata="([^"]+)"')
_SCOPE = re.compile(r'scope="([^"]*)"')


class SignInError(RuntimeError):
    """An enrolment or a renewal that did not work. The message never carries a secret."""


def utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_name(endpoint: str) -> str:
    return hashlib.sha256(endpoint.encode()).hexdigest()[:24] + ".json"


@dataclass
class Credential:
    """One enrolment, as stored. ``doc`` holds the secrets; :meth:`public` is what may be shown."""

    path: Path
    doc: dict[str, Any]

    @property
    def endpoint(self) -> str:
        return str(self.doc["endpoint"])

    def public(self) -> dict[str, Any]:
        return {"signedIn": True, "account": str(self.doc.get("account") or ""), "method": str(self.doc.get("method"))}

    def summary(self) -> dict[str, Any]:
        out = {"endpoint": self.endpoint, **self.public(), "enrolledAt": self.doc.get("enrolled_at")}
        if self.doc.get("method") == "oauth":
            out.update(expiresAt=self.doc.get("expires_at"), renewable=bool(self.doc.get("refresh_token")),
                       renewedAt=self.doc.get("renewed_at"), issuer=self.doc.get("issuer"))
        return out


# -- small, careful HTTP ------------------------------------------------------------------------------------------

def _request(method: str, url: str, *, allow_private: bool = False, headers: dict[str, str] | None = None,
             data: dict[str, str] | None = None, json_body: Any = None, timeout: float = 20.0) -> httpx.Response:
    """One request to a checked public address, no redirects, the body read up to MAX_META_BYTES."""
    if not url.startswith("https://") and not allow_private:
        raise SignInError(f"refusing a non-https URL: {url}")
    try:
        pinned = resolve_public(url, allow_private=allow_private)
    except (BlockedAddress, UnresolvedHost) as exc:
        raise SignInError(f"{url}: {exc}") from exc
    sent = {"User-Agent": USER_AGENT, "Host": pinned.host_header, "Accept": "application/json",
            "Accept-Encoding": "identity", **(headers or {})}
    extensions = {"sni_hostname": pinned.sni_hostname} if pinned.sni_hostname else {}
    try:
        return _send(method, pinned, url, sent, extensions, data, json_body, timeout)
    except httpx.HTTPError as exc:
        raise SignInError(f"{url}: {type(exc).__name__}") from exc


def _send(method: str, pinned: Any, url: str, sent: dict[str, str], extensions: dict[str, Any],
          data: dict[str, str] | None, json_body: Any, timeout: float) -> httpx.Response:
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=min(timeout, 10.0)), follow_redirects=False,
                      verify=client_context()) as client:
        if data is not None:
            request = client.build_request(method, pinned.url, data=data, headers=sent, extensions=extensions)
        elif json_body is not None:
            request = client.build_request(method, pinned.url, json=json_body, headers=sent, extensions=extensions)
        else:
            request = client.build_request(method, pinned.url, headers=sent, extensions=extensions)
        response = client.send(request, stream=True)
        try:
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_META_BYTES:
                    raise SignInError(f"{url}: answer larger than {MAX_META_BYTES} bytes")
            response._content = body  # noqa: SLF001 - the stream was read by hand above, under the cap
        finally:
            response.close()
    return response


def _json(response: httpx.Response, what: str) -> dict[str, Any]:
    try:
        doc = json.loads(response.content)
    except ValueError as exc:
        raise SignInError(f"{what}: not JSON (HTTP {response.status_code})") from exc
    if not isinstance(doc, dict):
        raise SignInError(f"{what}: not a JSON object")
    return doc


_TOKENISH = re.compile(r"[A-Za-z0-9_\-.~+/=]{20,}")


def _oauth_error(response: httpx.Response, *, explain: bool = False) -> str:
    """The OAuth error code of a refused token request. With *explain* (enrolment, read by the owner in a terminal)
    also the server's own one-line reason, with anything long enough to be a token or code cut out; never in a
    crawl's status detail, which is public."""
    code = f"HTTP {response.status_code}"
    reason = ""
    with contextlib.suppress(Exception):
        doc = json.loads(response.content)
        if isinstance(doc.get("error"), str) and _ERROR_CODE.fullmatch(doc["error"]):
            code = doc["error"]
        for key in ("error_description", "message", "detail"):
            if isinstance(doc.get(key), str) and doc[key].strip():
                reason = _TOKENISH.sub("…", " ".join(doc[key].split()))[:160]
                break
    if not reason and explain:
        reason = _TOKENISH.sub("…", " ".join(response.content[:300].decode("utf-8", "replace").split()))[:160]
    return f"{code} ({reason})" if explain and reason else code


# A token endpoint that refuses the RFC 8707 resource parameter (Supabase, 31 December 2026: 422) is asked once more
# without it; the enrolment remembers, so renewals leave it out too.
_RETRY_WITHOUT_RESOURCE = frozenset((400, 422))


def _token_request(doc: dict[str, Any], form: dict[str, str], *, allow_private: bool) -> httpx.Response:
    headers = _client_auth(doc, form)
    if doc.get("resource") and doc.get("send_resource", True):
        form["resource"] = doc["resource"]
    response = _request("POST", doc["token_endpoint"], allow_private=allow_private, data=form, headers=headers)
    if (response.status_code in _RETRY_WITHOUT_RESOURCE and "resource" in form
            and _oauth_error(response) not in ("invalid_grant", "invalid_client")):
        form.pop("resource")
        retry = _request("POST", doc["token_endpoint"], allow_private=allow_private, data=form, headers=headers)
        if retry.status_code == 200:
            doc["send_resource"] = False
        return retry
    return response


# -- discovery: what the endpoint, its protected-resource metadata and its authorization server say ---------------

def _origin(url: str) -> tuple[str, str]:
    parts = urllib.parse.urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}", parts.path.rstrip("/")


def challenge(endpoint: str, *, allow_private: bool = False) -> tuple[int, str | None, str | None]:
    """POST initialize without credentials: (HTTP status, resource_metadata URL, scope) from WWW-Authenticate."""
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "histor", "version": "signin"}}}
    response = _request("POST", endpoint, allow_private=allow_private, json_body=body,
                        headers={"Accept": "application/json, text/event-stream"})
    header = response.headers.get("www-authenticate", "")
    meta = _RESOURCE_METADATA.search(header)
    scope = _SCOPE.search(header)
    return response.status_code, meta.group(1) if meta else None, scope.group(1) if scope else None


def protected_resource(endpoint: str, hinted: str | None, *, allow_private: bool = False) -> dict[str, Any]:
    """RFC 9728 metadata: the URL the 401 named, else the well-known paths (with and without the endpoint's path)."""
    origin, path = _origin(endpoint)
    tried = [hinted] if hinted else []
    tried += [f"{origin}/.well-known/oauth-protected-resource{path}", f"{origin}/.well-known/oauth-protected-resource"]
    for url in dict.fromkeys(tried):
        with contextlib.suppress(SignInError):
            response = _request("GET", url, allow_private=allow_private)
            if response.status_code == 200:
                doc = _json(response, url)
                if isinstance(doc.get("authorization_servers"), list) and doc["authorization_servers"]:
                    return doc
    raise SignInError(f"{endpoint}: no protected-resource metadata naming an authorization server "
                      "(this server may take a fixed token instead: use `histor signin token`)")


def authorization_server(issuer: str, *, allow_private: bool = False) -> dict[str, Any]:
    """RFC 8414 / OpenID discovery for *issuer*, path-inserted first as RFC 8414 section 3.1 says."""
    origin, path = _origin(issuer)
    tried = ([f"{origin}/.well-known/oauth-authorization-server{path}", f"{origin}/.well-known/openid-configuration{path}",
              f"{origin}{path}/.well-known/openid-configuration"] if path else
             [f"{origin}/.well-known/oauth-authorization-server", f"{origin}/.well-known/openid-configuration"])
    for url in tried:
        with contextlib.suppress(SignInError):
            response = _request("GET", url, allow_private=allow_private)
            if response.status_code == 200:
                doc = _json(response, url)
                if doc.get("authorization_endpoint") and doc.get("token_endpoint"):
                    return doc
    raise SignInError(f"{issuer}: no authorization server metadata")


def register_client(meta: dict[str, Any], redirect_uri: str, *, allow_private: bool = False) -> dict[str, Any]:
    """RFC 7591 dynamic client registration as a public client (no secret, PKCE)."""
    endpoint = meta.get("registration_endpoint")
    if not endpoint:
        raise SignInError("the authorization server offers no dynamic client registration (register a client in the "
                          "service's developer settings and pass --client-id, or use `histor signin token`)")
    response = _request("POST", str(endpoint), allow_private=allow_private, json_body={
        "client_name": CLIENT_NAME, "client_uri": CLIENT_URI, "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    })
    if response.status_code not in (200, 201):
        raise SignInError(f"client registration refused: {_oauth_error(response, explain=True)}")
    doc = _json(response, "client registration")
    if not isinstance(doc.get("client_id"), str):
        raise SignInError("client registration returned no client_id")
    return doc


def preregistered_client(meta: dict[str, Any], client_id: str, client_secret: str | None) -> dict[str, Any]:
    """A client the owner registered by hand in the service's developer settings.

    For authorization servers without RFC 7591 (Asana, Box, 1 January 2027: metadata without a registration_endpoint).
    With a secret, the client authenticates at the token endpoint the way the server's metadata allows, the body first
    (client_secret_post), else HTTP Basic; RFC 8414 makes client_secret_basic the default when the list is missing.
    Without a secret it is a public client, PKCE alone.
    """
    client_id = client_id.strip()
    secret = (client_secret or "").strip()
    if not client_id or any(c.isspace() for c in client_id):
        raise SignInError("the client id is empty or contains spaces")
    if any(c.isspace() for c in secret):
        raise SignInError("the client secret contains spaces")
    if not secret:
        return {"client_id": client_id, "token_endpoint_auth_method": "none"}
    methods = meta.get("token_endpoint_auth_methods_supported") or ["client_secret_basic"]
    for method in ("client_secret_post", "client_secret_basic"):
        if method in methods:
            return {"client_id": client_id, "client_secret": secret, "token_endpoint_auth_method": method}
    raise SignInError("the authorization server takes no client secret at its token endpoint "
                      f"(it lists {', '.join(map(str, methods))})")


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def _client_auth(doc: dict[str, Any], form: dict[str, str]) -> dict[str, str]:
    """Client authentication at the token endpoint, the way the client was registered."""
    method = doc.get("token_auth") or "none"
    form["client_id"] = doc["client_id"]
    # A server that hands out a secret although "none" was asked for wants it back (Supabase, 31 December 2026:
    # "Required parameter: client_secret", with the registration answering token_endpoint_auth_method "none").
    if method in ("client_secret_post", "none") and doc.get("client_secret"):
        form["client_secret"] = doc["client_secret"]
    elif method == "client_secret_basic" and doc.get("client_secret"):
        form.pop("client_id")
        pair = f"{urllib.parse.quote(doc['client_id'], safe='')}:{urllib.parse.quote(doc['client_secret'], safe='')}"
        return {"Authorization": "Basic " + base64.b64encode(pair.encode()).decode()}
    return {}


def _token_fields(doc: dict[str, Any], answer: dict[str, Any], now: float) -> None:
    token = answer.get("access_token")
    if not isinstance(token, str) or not token:
        raise SignInError("the token endpoint returned no access_token")
    kind = str(answer.get("token_type") or "Bearer")
    if kind.lower() != "bearer":
        raise SignInError(f"token type {kind!r} is not supported (Bearer only)")
    doc["access_token"] = token
    expires = answer.get("expires_in")
    doc["expires_at"] = (datetime.fromtimestamp(now + int(expires), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                         if isinstance(expires, int | float) and expires > 0 else None)
    if isinstance(answer.get("refresh_token"), str) and answer["refresh_token"]:
        doc["refresh_token"] = answer["refresh_token"]   # rotated: the old one may already be void
    if isinstance(answer.get("scope"), str):
        doc["scope"] = answer["scope"]


# -- the store ----------------------------------------------------------------------------------------------------

class SignInStore:
    """The enrolments in one directory, one file per endpoint, read when used (an operator may add one at any time)."""

    def __init__(self, directory: Path, *, allow_private: bool = False, clock: Any = time.time) -> None:
        self.directory = Path(directory)
        self.allow_private = allow_private
        self.clock = clock
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._listing: tuple[float, dict[str, Path]] | None = None

    # reading -----------------------------------------------------------------------------------------------------

    def _index(self) -> dict[str, Path]:
        """endpoint → file, re-read when the directory changes (an enrolment added or removed)."""
        try:
            stamp = self.directory.stat().st_mtime
        except OSError:
            return {}
        with self._guard:
            if self._listing and self._listing[0] == stamp:
                return self._listing[1]
            out: dict[str, Path] = {}
            for path in sorted(self.directory.glob("*.json")):
                with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
                    doc = json.loads(path.read_text())
                    if doc.get("format") == FORMAT and path.name == file_name(doc["endpoint"]):
                        out[doc["endpoint"]] = path
            self._listing = (stamp, out)
            return out

    def endpoints(self) -> list[str]:
        return sorted(self._index())

    def lookup(self, endpoint: str) -> Credential | None:
        path = self._index().get(endpoint)
        if path is None:
            return None
        try:
            return Credential(path, json.loads(path.read_text()))
        except (OSError, ValueError):
            return None

    # writing -----------------------------------------------------------------------------------------------------

    def save(self, doc: dict[str, Any]) -> Path:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self.directory / file_name(doc["endpoint"])
        tmp = path.with_suffix(f".tmp-{os.getpid()}-{secrets.token_hex(4)}")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w") as fh:
                json.dump(doc, fh, indent=1, sort_keys=True)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        finally:
            with contextlib.suppress(FileNotFoundError):
                tmp.unlink()
        with self._guard:
            self._listing = None
        return path

    def remove(self, endpoint: str) -> bool:
        path = self._index().get(endpoint)
        if path is None:
            return False
        path.unlink()
        with self._guard:
            self._listing = None
        return True

    # using -------------------------------------------------------------------------------------------------------

    def _lock(self, endpoint: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(endpoint, threading.Lock())

    def _expiring(self, doc: dict[str, Any]) -> bool:
        stamp = doc.get("expires_at")
        if not stamp:
            return False
        at = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).timestamp()
        return self.clock() >= at - RENEW_EARLY_S

    def renew(self, cred: Credential) -> Credential:
        """Trade the refresh token for a new access token, under a lock this process and others both respect."""
        with self._lock(cred.endpoint), open(cred.path.with_suffix(".lock"), "a") as lockfile:
            fcntl.flock(lockfile, fcntl.LOCK_EX)
            fresh = self.lookup(cred.endpoint) or cred
            if fresh.doc.get("access_token") != cred.doc.get("access_token"):
                return fresh   # another worker or process renewed it while we waited
            doc = dict(fresh.doc)
            if doc.get("method") != "oauth" or not doc.get("refresh_token"):
                raise SignInError("this enrolment cannot be renewed; enrol it again")
            form = {"grant_type": "refresh_token", "refresh_token": doc["refresh_token"]}
            now = self.clock()
            response = _token_request(doc, form, allow_private=self.allow_private)
            if response.status_code != 200:
                raise SignInError(f"renewal refused: {_oauth_error(response)}")
            _token_fields(doc, _json(response, "token endpoint"), now)
            doc["renewed_at"] = utcnow()
            self.save(doc)
            return Credential(cred.path, doc)

    def bearer(self, endpoint: str) -> tuple[Credential | None, str | None]:
        cred = self.lookup(endpoint)
        if cred is None:
            return None, None
        if self._expiring(cred.doc) and cred.doc.get("refresh_token"):
            cred = self.renew(cred)
        return cred, cred.doc.get("access_token")

    def read(self, reader: McpReader, endpoint: str, *, handshake_only: bool = False
             ) -> tuple[Observation, dict[str, Any] | None]:
        """Read *endpoint* signed in when it is enrolled, else openly. Returns the observation and the access record
        (None for an open read). A 401 with a credential is renewed once and read again; a renewal that is refused
        becomes ``signin-expired``: HISTOR's side has to enrol the server again, the server did nothing."""
        try:
            cred, token = self.bearer(endpoint)
        except SignInError as exc:
            cred = self.lookup(endpoint)
            return (Observation(status=SIGNIN_EXPIRED, detail=f"HISTOR's sign-in needs renewing ({exc})"),
                    cred.public() if cred else None)
        if cred is None or not token:
            return (reader.list_tools(endpoint, handshake_only=True) if handshake_only else reader.list_tools(endpoint)), None
        obs = reader.list_tools(endpoint, handshake_only=handshake_only, bearer=token)
        if obs.status == "http-401" and cred.doc.get("refresh_token"):
            try:
                cred = self.renew(cred)
            except SignInError as exc:
                return (Observation(status=SIGNIN_EXPIRED, detail=f"HISTOR's sign-in needs renewing ({exc})"),
                        cred.public())
            obs = reader.list_tools(endpoint, handshake_only=handshake_only, bearer=cred.doc.get("access_token"))
        if obs.status == "http-401":
            obs = Observation(status=SIGNIN_EXPIRED, detail="the server refused HISTOR's sign-in (HTTP 401)")
        # A path the site's robots.txt closes is not asked at all, signed in or not: nothing was read with the account,
        # so the observation carries no access record (Linear and Sentry, 1 January 2027, showed "signed in" on a
        # robots-disallowed row).
        if obs.status in (ROBOTS_DISALLOWED, ROBOTS_UNREACHABLE):
            return obs, None
        return obs, cred.public()


# -- enrolment (run by the owner of the accounts, on a machine with a browser) ----------------------------------------

def _wait_for_code(port: int, state: str, timeout_s: float) -> str:
    """Serve one redirect on 127.0.0.1:*port* and return its authorization code."""
    got: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the http.server API
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            if urllib.parse.urlsplit(self.path).path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            if query.get("state", [""])[0] != state:
                got["error"] = "state does not match"
            elif "error" in query:
                got["error"] = query["error"][0][:64]
            else:
                got["code"] = query.get("code", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(("HISTOR: done, you can close this tab." if "code" in got else
                              "HISTOR: the sign-in did not complete; see the terminal.").encode())

        def log_message(self, *_: Any) -> None:
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    server.timeout = 1.0
    deadline = time.monotonic() + timeout_s
    try:
        while not got and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if "code" not in got or not got["code"]:
        raise SignInError(got.get("error") or "no redirect arrived in time")
    return got["code"]


def enrol_oauth(store: SignInStore, endpoint: str, account: str, *, port: int = 8765, scope: str | None = None,
                open_browser: bool = True, timeout_s: float = 600.0, out: Any = sys.stderr,
                redirect_host: str = "127.0.0.1", client_id: str | None = None,
                client_secret: str | None = None) -> Credential:
    status, hinted, challenged_scope = challenge(endpoint, allow_private=store.allow_private)
    if status != 401:
        raise SignInError(f"{endpoint} answered HTTP {status} without credentials, not 401: nothing to sign in to")
    resource_meta = protected_resource(endpoint, hinted, allow_private=store.allow_private)
    issuer = str(resource_meta["authorization_servers"][0])
    meta = authorization_server(issuer, allow_private=store.allow_private)
    # RFC 8252 prefers the loopback literal; some authorization servers' firewalls refuse any request that carries
    # "127.0.0.1" (Typeform, 1 January 2027: 403 for every authorize URL with it, 302 with localhost), so the owner
    # may pass --redirect-host localhost. The listener below answers on the IPv4 loopback either way.
    if redirect_host not in ("127.0.0.1", "localhost"):
        raise SignInError("the redirect host must be 127.0.0.1 or localhost")
    redirect_uri = f"http://{redirect_host}:{port}/callback"
    if client_id is not None:
        client = preregistered_client(meta, client_id, client_secret)
    else:
        client = register_client(meta, redirect_uri, allow_private=store.allow_private)
    verifier, code_challenge = pkce()
    state = secrets.token_urlsafe(24)
    resource = str(resource_meta.get("resource") or endpoint)
    wanted = scope if scope is not None else (challenged_scope or " ".join(resource_meta.get("scopes_supported") or []))
    # A refresh token is what keeps an enrolment alive past its first access token. Some servers hand one out only for
    # offline_access, which their authorization server lists but the protected resource does not (Amplitude EU,
    # 31 December 2026: a 24-hour token and no refresh token). Asked for whenever the server says it knows it.
    if scope is None and "offline_access" in (meta.get("scopes_supported") or []) and "offline_access" not in wanted.split():
        wanted = f"{wanted} offline_access".strip()
    query = {"response_type": "code", "client_id": client["client_id"], "redirect_uri": redirect_uri,
             "code_challenge": code_challenge, "code_challenge_method": "S256", "state": state, "resource": resource}
    if wanted:
        query["scope"] = wanted
    url = str(meta["authorization_endpoint"]) + ("&" if "?" in str(meta["authorization_endpoint"]) else "?") + \
        urllib.parse.urlencode(query)
    print(f"Sign in as HISTOR's account ({account}) and approve, in this browser window:\n\n{url}\n", file=out)
    if open_browser:
        import webbrowser
        with contextlib.suppress(Exception):
            webbrowser.open(url)
    code = _wait_for_code(port, state, timeout_s)
    doc: dict[str, Any] = {
        "format": FORMAT, "endpoint": endpoint, "account": account, "method": "oauth", "enrolled_at": utcnow(),
        "issuer": issuer, "token_endpoint": str(meta["token_endpoint"]), "resource": resource,
        "client_id": client["client_id"], "redirect_uri": redirect_uri,
        "token_auth": client.get("token_endpoint_auth_method") or "none",
    }
    if client.get("client_secret"):
        doc["client_secret"] = client["client_secret"]
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri, "code_verifier": verifier}
    now = store.clock()
    response = _token_request(doc, form, allow_private=store.allow_private)
    if response.status_code != 200:
        raise SignInError(f"code exchange refused: {_oauth_error(response, explain=True)}")
    _token_fields(doc, _json(response, "token endpoint"), now)
    path = store.save(doc)
    return Credential(path, doc)


def enrol_token(store: SignInStore, endpoint: str, account: str, token: str) -> Credential:
    token = token.strip()
    if not token or any(c.isspace() for c in token):
        raise SignInError("the token is empty or contains spaces")
    doc = {"format": FORMAT, "endpoint": endpoint, "account": account, "method": "token", "enrolled_at": utcnow(),
           "access_token": token, "expires_at": None}
    return Credential(store.save(doc), doc)


def _check(store: SignInStore, endpoint: str, out: Any) -> int:
    obs, access = store.read(McpReader(timeout=20.0, allow_private=store.allow_private), endpoint)
    line = {"endpoint": endpoint, "status": obs.status, "signedIn": bool(access), "detail": obs.detail or None,
            "tools": [t.get("name") for t in obs.tools or [] if isinstance(t, dict)]}
    print(json.dumps(line, ensure_ascii=False), file=out)
    return 0 if obs.status == "ok" else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="histor signin", description=__doc__.split("\n\n")[0])
    parser.add_argument("--dir", default=os.environ.get("HISTOR_SIGNIN_DIR", "signin"),
                        help="the enrolment directory (HISTOR_SIGNIN_DIR; default ./signin)")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add", help="enrol an endpoint through the MCP authorization flow (opens a browser)")
    add.add_argument("endpoint")
    add.add_argument("--account", required=True, help="public description of HISTOR's account, shown with readings")
    add.add_argument("--port", type=int, default=8765, help="local port for the redirect (default 8765)")
    add.add_argument("--scope", default=None, help="scopes to ask for (default: what the server names)")
    add.add_argument("--no-browser", action="store_true", help="print the URL only")
    add.add_argument("--redirect-host", choices=("127.0.0.1", "localhost"), default="127.0.0.1",
                     help="host of the redirect URI (localhost for servers whose firewall refuses 127.0.0.1)")
    add.add_argument("--client-id", default=None,
                     help="a client registered by hand in the service's developer settings, for servers without "
                          "dynamic client registration; its secret is asked for without echo (empty: public client). "
                          "Register the redirect URI http://<redirect host>:<port>/callback there")
    tok = sub.add_parser("token", help="enrol an endpoint with a fixed token, read from the terminal without echo")
    tok.add_argument("endpoint")
    tok.add_argument("--account", required=True)
    sub.add_parser("list", help="the enrolments, without secrets")
    chk = sub.add_parser("check", help="read one enrolled endpoint signed in and print its tool names")
    chk.add_argument("endpoint")
    rem = sub.add_parser("remove", help="delete an enrolment")
    rem.add_argument("endpoint")
    args = parser.parse_args(argv)
    store = SignInStore(Path(args.dir))
    try:
        if args.command == "add":
            secret = None
            if args.client_id is not None:
                secret = getpass.getpass(f"client secret for {args.client_id} (not shown; empty for a public client): ")
            cred = enrol_oauth(store, args.endpoint, args.account, port=args.port, scope=args.scope,
                               open_browser=not args.no_browser, redirect_host=args.redirect_host,
                               client_id=args.client_id, client_secret=secret)
            print(json.dumps(cred.summary()), file=sys.stderr)
            return _check(store, args.endpoint, sys.stdout)
        if args.command == "token":
            token = getpass.getpass(f"token for {args.endpoint} (not shown): ")
            enrol_token(store, args.endpoint, args.account, token)
            return _check(store, args.endpoint, sys.stdout)
        if args.command == "list":
            for endpoint in store.endpoints():
                cred = store.lookup(endpoint)
                if cred:
                    print(json.dumps(cred.summary(), ensure_ascii=False))
            return 0
        if args.command == "check":
            if store.lookup(args.endpoint) is None:
                print(f"{args.endpoint} is not enrolled in {args.dir}", file=sys.stderr)
                return 2
            return _check(store, args.endpoint, sys.stdout)
        if args.command == "remove":
            return 0 if store.remove(args.endpoint) else 2
    except SignInError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 2
