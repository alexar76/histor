"""``histor declare``: put your server's tool-set digest into the server.json you publish to the MCP registry.

    histor declare server.json --url https://example.com/mcp             # show what would change
    histor declare server.json --url https://example.com/mcp --write     # write it, then `mcp-publisher publish`
    histor declare server.json --stdio "node dist/index.js" --check      # in CI: exit 1 when server.json is behind

The digest is the mcp-tool-set-digest/1 contract digest of the list your server returns from ``tools/list``
(every tool's name, description, inputSchema and outputSchema, RFC 8785, SHA-256), computed here, at publish
time, from the server itself. It goes into the registry's field for publisher metadata::

    "_meta": {
      "io.modelcontextprotocol.registry/publisher-provided": {
        "dev.modelmarket.histor/tool-sets": {"mtl": "1", "sets": [{"digest": "sha256-…", "count": 23}]}
      }
    }

Anyone can recompute it from what the server serves: HISTOR shows it next to what it reads, and a gateway or a
client can compare it with the list it gets. Sources are the ones ``histor tool-cost`` takes: ``--url`` (a
streamable HTTP endpoint; local addresses allowed, this runs on your machine), ``--stdio`` (started here, asked
``tools/list``, stopped) or ``--tools`` (a saved tools/list result, or ``-`` for stdin).

A server whose tool set depends on where it runs declares one set per condition: ``--when "the runner is
installed"``. A set is replaced by the one read under the same condition (no ``--when``: the set without one); the
others stay, and so does a declaration file named under ``url``. ``--only`` drops the others.

If the entry also lists its tools under ``tools`` in the same metadata, by name, the command says when those names
differ from the ones the server serves; it does not change that list.

After the result the command prints a README badge line for each endpoint or package of the entry that HISTOR
observes: the image is the server's state in the public log and the link is its page there.

Exit codes: 0 done (or, with ``--check``, server.json declares the set the server serves); 1 ``--check`` found
server.json behind; 2 the server.json or the tool list could not be read.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from histor.declared import FIELD, MAX_SETS, PUBLISHER_PROVIDED, _when, declared_tool_sets
from histor.registry import targets_from_servers
from histor.subject import MtlError, tool_set_digest
from histor.toolcost_cli import SourceError, tools_from_json, tools_from_stdio, tools_from_url


def read_tools(args: argparse.Namespace) -> list[Any]:
    if args.tools:
        try:
            text = sys.stdin.read() if args.tools == "-" else Path(args.tools).read_text(encoding="utf-8")
            return tools_from_json(json.loads(text))
        except (OSError, ValueError) as exc:
            raise SourceError(f"{args.tools}: {exc}") from exc
    if args.stdio:
        return tools_from_stdio(args.stdio, args.timeout)
    if args.url:
        return tools_from_url(args.url, args.timeout)
    raise SourceError("say where the tools come from: --url URL, --stdio COMMAND or --tools FILE")


def _indent(text: str) -> int | str:
    """The indentation the file already uses, so a write changes only the lines it has to."""
    for line in text.splitlines()[1:]:
        stripped = line.lstrip(" \t")
        if stripped and stripped != line:
            lead = line[: len(line) - len(stripped)]
            return "\t" if lead.startswith("\t") else len(lead)
    return 2


def merge(server: dict[str, Any], new_set: dict[str, Any], only: bool) -> tuple[dict[str, Any], str]:
    """server.json with *new_set* declared, and what changed: "unchanged", "added" or "replaced"."""
    meta = server.setdefault("_meta", {})
    if not isinstance(meta, dict):
        raise SourceError('server.json: "_meta" is not an object')
    provided = meta.setdefault(PUBLISHER_PROVIDED, {})
    if not isinstance(provided, dict):
        raise SourceError(f'server.json: "_meta"."{PUBLISHER_PROVIDED}" is not an object')
    block = provided.get(FIELD)
    if not isinstance(block, dict) or block.get("mtl") != "1":
        block = {"mtl": "1"}
    old = block.get("sets") if isinstance(block.get("sets"), list) else []
    same_when = [s for s in old if isinstance(s, dict) and _when(s.get("when")) == new_set.get("when")]
    if same_when == [new_set] and (not only or len(old) == 1):
        return server, "unchanged"
    kept = [] if only else [s for s in old if not (isinstance(s, dict) and _when(s.get("when")) == new_set.get("when"))
                            and not (isinstance(s, dict) and s.get("digest") == new_set["digest"])]
    if len(kept) >= MAX_SETS:
        raise SourceError(f"server.json already declares {len(kept)} other sets; HISTOR reads at most {MAX_SETS} "
                          f"(--only keeps just this one, or list them in a file named under \"url\")")
    rebuilt = {"mtl": "1", "sets": [*kept, new_set]}
    if "url" in block:
        rebuilt["url"] = block["url"]
    provided[FIELD] = rebuilt
    return server, "replaced" if same_when or (only and old) else "added"


def names_note(provided: Any, tools: list[Any]) -> str | None:
    """When the entry's own ``tools`` list names other tools than the server serves, say which."""
    listed = provided.get("tools") if isinstance(provided, dict) else None
    if not isinstance(listed, list) or not listed:
        return None
    names = set()
    for t in listed:
        name = t if isinstance(t, str) else t.get("name") if isinstance(t, dict) else None
        if not isinstance(name, str):
            return None
        names.add(name.strip())
    served = {t["name"] for t in tools if isinstance(t, dict) and isinstance(t.get("name"), str)}
    if names == served:
        return None
    parts = []
    if served - names:
        parts.append("served but not in your \"tools\" list: " + ", ".join(sorted(served - names)[:20]))
    if names - served:
        parts.append("in your \"tools\" list but not served: " + ", ".join(sorted(names - served)[:20]))
    return "; ".join(parts)


HISTOR_PAGES = "https://histor.modelmarket.dev"


def badge_lines(server: dict[str, Any]) -> list[str]:
    """README lines for this server.json: one badge per endpoint or package HISTOR observes from the entry,
    linked to its page in the public log. The ids are the ones HISTOR gives the same entry, computed the
    same way (histor.registry.targets_from_servers), so the links work as soon as HISTOR lists the version."""
    targets = [t for t in targets_from_servers([server], observe_packages=True) if not t.skip_reason]
    return [f"[![MCP tool definitions on HISTOR]({HISTOR_PAGES}/badge/{t.id}.svg)]({HISTOR_PAGES}/s/{t.id})"
            for t in targets[:4]]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="histor declare", description=__doc__.split("\n\n")[0])
    p.add_argument("server_json", metavar="SERVER_JSON", help="the server.json you publish with mcp-publisher")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--url", metavar="URL", help="a streamable HTTP MCP endpoint")
    src.add_argument("--stdio", metavar="COMMAND", help='start the server, e.g. "node dist/index.js"')
    src.add_argument("--tools", metavar="FILE", help="a saved tools/list result, or - for stdin")
    p.add_argument("--timeout", type=float, default=60.0, help="seconds for the whole listing (default 60)")
    p.add_argument("--when", metavar="TEXT", help="the condition under which the server serves this set")
    p.add_argument("--only", action="store_true", help="declare only this set, dropping any others")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="write the result into SERVER_JSON")
    mode.add_argument("--check", action="store_true", help="exit 1 unless SERVER_JSON already declares this set")
    args = p.parse_args(argv)

    path = Path(args.server_json)
    try:
        text = path.read_text(encoding="utf-8")
        server = json.loads(text)
        if not isinstance(server, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as exc:
        print(f"{path}: {exc}", file=sys.stderr)
        return 2
    try:
        tools = read_tools(args)
        digest, entries = tool_set_digest(tools)
    except (SourceError, MtlError) as exc:
        print(f"tool list: {exc}", file=sys.stderr)
        return 2
    new_set: dict[str, Any] = {"digest": digest, "count": len(entries)}
    when = _when(args.when)
    if when:
        new_set["when"] = when

    note = names_note((server.get("_meta") or {}).get(PUBLISHER_PROVIDED) if isinstance(server.get("_meta"), dict)
                      else None, entries)
    if args.check:
        declared, ignored, _ = declared_tool_sets(server)
        for reason in ignored:
            print(f"not taken: {reason}", file=sys.stderr)
        hit = any(s["digest"] == digest for s in declared)
        print(f"{'declared' if hit else 'NOT declared'}: {digest} ({len(entries)} tools)"
              + ("" if hit else f"; run `histor declare {args.server_json} ... --write` before publishing"))
        if note:
            print(f"note: {note}")
        return 0 if hit else 1

    try:
        server, change = merge(server, new_set, args.only)
    except SourceError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    declared, ignored, _ = declared_tool_sets(server)
    if ignored or not any(s == new_set for s in declared):        # what HISTOR itself would take from it
        print("the block would not be taken: " + "; ".join(ignored or ["digest missing"]), file=sys.stderr)
        return 2
    block = server["_meta"][PUBLISHER_PROVIDED][FIELD]
    print(f"{change}: {digest} ({len(entries)} tools){' when ' + when if when else ''}")
    if note:
        print(f"note: {note}")
    badges = badge_lines(server)
    if badges:
        print("README badge (what the public log observes at this server; live once HISTOR lists the entry):")
        for line in badges:
            print("  " + line)
    if args.write:
        if change != "unchanged":
            out = json.dumps(server, ensure_ascii=False, indent=_indent(text))
            path.write_text(out + ("\n" if text.endswith("\n") else ""), encoding="utf-8")
            print(f"wrote {path}")
    else:
        print(json.dumps({FIELD: block}, ensure_ascii=False, indent=2))
    return 0
