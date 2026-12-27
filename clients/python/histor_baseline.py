"""Compare an MCP server's tool list with what HISTOR's signed daily file says the public is served.

    python3 histor_baseline.py check https://mcp.deepwiki.com/mcp        one server
    python3 histor_baseline.py litellm http://localhost:4000             every server of a LiteLLM proxy
    python3 histor_baseline.py litellm http://localhost:4000 --pin       … and pin the ones that match

HISTOR is not asked about any server: the file is the same for everyone and is downloaded whole (about 9 MB), once a
day. The tool lists are read by this machine from the servers themselves.

From code:

    from histor_baseline import Baseline
    baseline = Baseline.fetch("histor-baseline.jsonl.gz")          # downloads when the copy is older than a day
    baseline.check("https://example.com/mcp", tools)["match"]     # tools: the array of a tools/list result

``match``: ``same`` (the set HISTOR last read there), ``previously-observed`` (an earlier one), ``same-other-revision``
(the set the server lists after ``initialize``, where it lists another one in MCP 2026-07-28), ``different``, or
``not-in-baseline`` (not listed in the registries, needs a sign-in, did not answer, or opted out: it says nothing
about the server). ``same`` means "what everybody is served", not "safe".

The tool-set digest covers names, descriptions and schemas, not ``annotations`` (``readOnlyHint``, ``destructiveHint``:
what a client uses to decide whether to ask a person first). With ``same`` the answer also carries ``annotations``:
``same``, ``different``, or ``not-recorded`` when the file has no annotations digest for that server. The command line
prints ``different-annotations`` for a set that matches with other hints, exits 1 and does not pin it.

``pins`` in ``observed`` (``["mcp<2"]``): a fresh install of the package does not start, and HISTOR read the set with that
dependency held back. The row then has no ``firstPinned``, ``unchangedSince`` or ``changes``.

``observers`` in the answer: other public observers (``baseline.header["observers"]``) whose newest reading of the
endpoint is the very set you got. They read from their own machines, so a set that is ``different`` from HISTOR's and
has an observer is a server that changed or answers in turns, not one that shows it to you alone. Empty means that none
of them read that set, which is common: they do not read every server.

Python 3.9+, ``cryptography`` (LiteLLM already installs it) and ``tool_set_digest.py`` from the same page.
Format and limits: https://histor.modelmarket.dev/datasets/baseline/ . Licence: Apache-2.0 OR MIT.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from tool_set_digest import DigestError, canonical, digests

URL = "https://histor.modelmarket.dev/datasets/baseline/histor-baseline.jsonl.gz"
# The key of the public log: "publicKeyHex" at https://histor.modelmarket.dev/api/v1/issuer .
LOG_DID = "did:key:z6Mko1qrqDuDGZmbYanhUTadkRZ5JUWPfY7mUnZVcjPaVc3u"
LOG_KEY = "7f3650c327e3d00b6a77117e9714b829a6c1b42a364c38420ae363a3e0bad1c4"
TYPE = "histor.baseline/v1"
AGENT = "histor-baseline-check/1"
MAX_FILE = 64 * 1024 * 1024
MAX_ROWS = 256 * 1024 * 1024
MAX_ANSWER = 16 * 1024 * 1024
MAX_TOOLS = 5000        # as HISTOR's own reader: a longer list is refused, never compared in part
MAX_EMPTY_PAGES = 20    # pages are not counted as such; only those that carry no tool are
_CONTRACT = ("name", "description", "inputSchema", "outputSchema")


class BaselineError(ValueError):
    """The file is not a baseline signed by the expected log, or a server gave no usable tool list."""


class Baseline:
    """A verified file: ``header`` is what the log signed, ``rows`` maps an endpoint to its row."""

    def __init__(self, data: bytes, *, did: str = LOG_DID, key: str = LOG_KEY) -> None:
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as fh:
                first, body = fh.readline(65536), fh.read(MAX_ROWS + 1)
            header = json.loads(first)
            signed = {k: v for k, v in header.items() if k != "signature"}
            value = header["signature"]["value"]
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
                base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)), canonical(signed).encode())
            if signed["type"] != TYPE or signed["log"] != did:
                raise BaselineError("signed, but not a baseline of the expected log")
        except InvalidSignature:
            raise BaselineError("the baseline is not signed by the expected log") from None
        except (OSError, EOFError, KeyError, TypeError, AttributeError, UnicodeError) as exc:
            raise BaselineError(f"not a baseline file ({type(exc).__name__})") from exc
        except json.JSONDecodeError as exc:
            raise BaselineError("not a baseline file (no header)") from exc
        if len(body) != signed["rowsBytes"] or hashlib.sha256(body).hexdigest() != signed["rowsSha256"]:
            raise BaselineError("the rows are not the ones the header signs")
        self.header: dict[str, Any] = signed
        self.rows: dict[str, dict[str, Any]] = {r["endpoint"]: r for r in map(json.loads, body.splitlines())}

    @classmethod
    def read(cls, path: str, **key: str) -> Baseline:
        """A file already on disk; nothing is downloaded."""
        with open(path, "rb") as fh:
            return cls(fh.read(MAX_FILE), **key)

    @classmethod
    def fetch(cls, cache: str, *, url: str = URL, **key: str) -> Baseline:
        """The day's file, kept at *cache*. The kept copy is used while it is younger than a day, when the download
        fails, and when the download is older than it (an old file still has a good signature)."""
        kept = None
        try:
            kept = cls.read(cache, **key)
            age = datetime.now(timezone.utc) - datetime.fromisoformat(kept.header["createdAt"].replace("Z", "+00:00"))  # noqa: UP017 (Python 3.9)
            if age.total_seconds() < 86400:
                return kept
        except (OSError, BaselineError):
            pass
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=60) as answer:
                data = answer.read(MAX_FILE + 1)
            fresh = cls(data, **key)
        except (OSError, BaselineError):
            if kept:
                return kept
            raise
        if kept and fresh.header["createdAt"] < kept.header["createdAt"]:
            return kept
        # Written aside and renamed: a second process never reads half a file.
        fd, partial = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(cache)))
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(partial, cache)
        return fresh

    def check(self, endpoint: str, tools: list[Any]) -> dict[str, Any]:
        """*endpoint*: the URL as the registry has it, or ``npm:<name>`` / ``pypi:<name>`` for a package.
        *tools* must be the array as the server sent it: ``outputSchema`` counts, order does not."""
        digest = digests(json.dumps(tools))[0]
        answer: dict[str, Any] = {"endpoint": endpoint, "toolSetDigest": digest, "baselineOf": self.header["createdAt"]}
        row = self.rows.get(endpoint)
        if row is None:
            return {"match": "not-in-baseline", **answer}
        answer["observers"] = (list(row.get("observers", ())) if digest == row["toolSetDigest"] else
                               [who for who, seen in row.get("observersOther", {}).items() if seen == digest])
        match = ("same" if digest == row["toolSetDigest"] else
                 "previously-observed" if digest in row.get("earlier", ()) else
                 "same-other-revision" if digest == row.get("otherRevision") else "different")
        if match == "same":
            # The row's annotations belong to the set it names, so they are compared only with that set.
            answer["annotations"] = ("not-recorded" if "annotationsDigest" not in row else
                                     "same" if annotations_digest(tools) == row["annotationsDigest"] else "different")
        return {"match": match, **answer, "observed": row}


def annotations_digest(tools: list[Any]) -> str | None:
    """SHA-256 over the RFC 8785 text of ``{"tools": {name: {"annotations": value}}}`` for the tools that carry an
    ``annotations`` member; None when none does. ``annotationsDigest`` in the file is this value for HISTOR's reading.
    As in HISTOR's record, of two tools with one name the one listed last that has any member beyond name,
    description, inputSchema and outputSchema counts."""
    last: dict[str, Any] = {}
    for tool in tools:
        if isinstance(tool, dict) and isinstance(tool.get("name"), str) and tool["name"] and any(k not in _CONTRACT for k in tool):
            last[tool["name"]] = tool
    kept = {name: {"annotations": tool["annotations"]} for name, tool in last.items() if "annotations" in tool}
    if not kept:
        return None
    return "sha256-" + base64.b64encode(hashlib.sha256(canonical({"tools": kept}).encode()).digest()).decode("ascii")


# -- reading a server -----------------------------------------------------------------------------


def _post(url: str, body: dict[str, Any], headers: dict[str, str], method: str = "POST") -> tuple[Any, Any]:
    request = urllib.request.Request(url, json.dumps(body).encode() if method == "POST" else None, method=method, headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": AGENT, **headers})
    with urllib.request.urlopen(request, timeout=30) as answer:
        if "text/event-stream" not in answer.headers.get("Content-Type", ""):
            text = answer.read(MAX_ANSWER)
            return (json.loads(text) if text.strip() else None), answer.headers
        # One JSON-RPC answer in a stream the server may keep open: stop at the event that carries our id.
        data, size = [], 0
        for raw in answer:
            size += len(raw)
            if size > MAX_ANSWER:
                raise BaselineError("the answer is too long")
            line = raw.decode("utf-8").rstrip("\r\n")
            if line.startswith("data:"):
                data.append(line[5:].lstrip(" "))
            elif not line and data:
                message, data = json.loads("\n".join(data)), []
                if message.get("id") == body.get("id"):
                    return message, answer.headers
    raise BaselineError("the server closed the stream without an answer")


def read_tools(endpoint: str) -> list[Any]:
    """``initialize`` and every page of ``tools/list`` over Streamable HTTP, without credentials: what HISTOR sees too."""
    message, headers = _post(endpoint, {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": AGENT, "version": "1"}}}, {})
    if not isinstance(message, dict) or not isinstance(message.get("result"), dict):
        raise BaselineError("the server refused initialize")
    session = {"MCP-Protocol-Version": str(message["result"].get("protocolVersion") or "2025-06-18")}
    if headers.get("Mcp-Session-Id"):
        session["Mcp-Session-Id"] = headers["Mcp-Session-Id"]
    _post(endpoint, {"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    tools: list[Any] = []
    params: dict[str, Any] = {}
    cursors: set[str] = set()
    page = empty = 0
    while True:  # a list that cannot be read to its end is refused, never compared as if it were whole
        page += 1
        message, _ = _post(endpoint, {"jsonrpc": "2.0", "id": page, "method": "tools/list", "params": params}, session)
        result = message.get("result") if isinstance(message, dict) else None
        if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
            raise BaselineError("the server gave no tool list")
        if not result["tools"]:
            empty += 1
            if empty > MAX_EMPTY_PAGES:
                raise BaselineError(f"more than {MAX_EMPTY_PAGES} pages without tools")
        tools += result["tools"]
        if len(tools) > MAX_TOOLS:
            raise BaselineError(f"more than {MAX_TOOLS} tools")
        cursor = result.get("nextCursor")
        if cursor is None:
            return tools
        if not isinstance(cursor, str) or not cursor or cursor in cursors:
            raise BaselineError("the server's page cursor is empty, repeated or not a string")
        cursors.add(cursor)
        params = {"cursor": cursor}


def _others(count: int) -> str:
    return f"{count} other observer{'' if count == 1 else 's'}"


def compare(baseline: Baseline, endpoint: str) -> tuple[str, str, list[Any]]:
    """(match, one line about it, the tools read). ``not read`` when this machine could not read the list;
    ``different-annotations`` when the set is the public one and its annotations are not."""
    try:
        tools = read_tools(endpoint)
        answer = baseline.check(endpoint, tools)
    except (OSError, ValueError, DigestError) as exc:
        return "not read", str(exc)[:160], []
    seen = answer.get("observed")
    if not seen:
        return answer["match"], "HISTOR has no reading of it", tools
    with_us, with_you = len(seen.get("observers", ())), len(answer["observers"])
    day = {k: str(seen.get(k) or "")[:10] for k in ("unchangedSince", "lastObserved")}
    if answer["match"] == "same" and answer["annotations"] == "different":
        return "different-annotations", (f"the {len(tools)} tools are the public set, but their annotations (readOnlyHint and "
                                         f"the like) are not the ones HISTOR read {day['lastObserved']} "
                                         f"https://histor.modelmarket.dev/s/{seen['id']}"), tools
    if answer["match"] == "same":
        hints = "" if answer["annotations"] == "same" else ", annotations not recorded"
        others = f", read by {_others(with_us)} too" if with_us else ""
        return "same", f"{len(tools)} tools, the public set since {day['unchangedSince']}{others}{hints}", tools
    others = (f"; {_others(with_you)} got the same as you" if with_you else "") + (
        f"; {_others(with_us)} got the public set" if with_us else "")
    return answer["match"], (f"you got {len(tools)} tools; the public set has {seen.get('toolCount')} and is unchanged since "
                             f"{day['unchangedSince']} (read {day['lastObserved']}){others} https://histor.modelmarket.dev/s/{seen['id']}"), tools


# -- LiteLLM --------------------------------------------------------------------------------------


def _pinned_as_read(pinned: Any, tools: list[Any]) -> bool:
    """Whether LiteLLM pinned the list that was compared: the server may have answered it differently."""
    if not isinstance(pinned, dict) or len(pinned) != len(tools):
        return False
    return all(isinstance(p := pinned.get(t["name"]), dict) and (p.get("description") or "") == (t.get("description") or "")
               and canonical(p.get("input_schema")) == canonical(t.get("inputSchema")) for t in tools)


def litellm(baseline: Baseline, proxy: str, key: str, pin: bool) -> int:
    """Compare every HTTP server of a LiteLLM proxy; with *pin*, pin those whose list is the public one."""
    auth = {"Authorization": f"Bearer {key}"}
    api = proxy.rstrip("/") + "/v1/mcp/server"
    servers, _ = _post(api, {}, auth, "GET")
    worst = 0
    for server in servers if isinstance(servers, list) else servers.get("data", []):
        name = server.get("alias") or server.get("server_name") or server["server_id"]
        if not str(server.get("url") or "").startswith(("http://", "https://")):
            print(f"{name}: skipped, not an HTTP server")
            continue
        match, why, tools = compare(baseline, server["url"])
        print(f"{name}: {match} ({why})")
        worst |= match in ("different", "different-annotations")
        if pin and match in ("same", "same-other-revision"):
            try:
                pinned, _ = _post(f"{api}/{server['server_id']}/pin", {}, auth)
            except urllib.error.HTTPError as exc:
                worst = 1
                print(f"{name}: not pinned, LiteLLM answered {exc.code}" + (
                    " (a server defined in config.yaml is pinned there, under pinned_tools)" if exc.code == 404 else ""))
                continue
            if _pinned_as_read(pinned, tools):
                print(f"{name}: pinned")
            else:
                worst = 1
                print(f"{name}: LiteLLM pinned another list than the one compared here (a guardrail, an override, or the "
                      f"server answered it differently); review it or unpin: DELETE {api}/{server['server_id']}/pin")
    return int(worst)


def main(argv: list[str]) -> int:
    pin = "--pin" in argv
    args = [a for a in argv if a != "--pin"]
    if len(args) != 2 or args[0] not in ("check", "litellm") or (pin and args[0] != "litellm"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    cache = os.environ.get("HISTOR_BASELINE_FILE") or "histor-baseline.jsonl.gz"
    try:
        baseline = Baseline.fetch(cache)
        print(f"baseline of {baseline.header['createdAt']}, {len(baseline.rows)} servers and packages, signature good")
        if args[0] == "check":
            match, why, _ = compare(baseline, args[1])
            print(f"{args[1]}: {match} ({why})")
            return 1 if match in ("different", "different-annotations") else 0
        key = os.environ.get("LITELLM_MASTER_KEY")
        if not key:
            print("set LITELLM_MASTER_KEY to a LiteLLM admin key", file=sys.stderr)
            return 2
        return litellm(baseline, args[1], key, pin)
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
