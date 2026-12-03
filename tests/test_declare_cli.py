"""`histor declare`: a publisher writes its tool-set digest into server.json before `mcp-publisher publish`, and
what it writes is exactly what HISTOR takes from the registry entry."""

from __future__ import annotations

import json

import pytest

from histor.__main__ import main as histor_main
from histor.declare_cli import main
from histor.declared import FIELD, PUBLISHER_PROVIDED, declared_tool_sets
from histor.subject import tool_set_digest
from tests.conftest import tool

TOOLS = [tool("convert", "Convert a value between units."), tool("list_units", "List the units.")]
DIGEST = tool_set_digest(TOOLS)[0]
MORE = [*TOOLS, tool("rates", "Exchange rates.")]
MORE_DIGEST = tool_set_digest(MORE)[0]
SERVER = {
    "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
    "name": "io.github.example/units",
    "description": "Units.",
    "version": "1.4.0",
    "remotes": [{"type": "streamable-http", "url": "https://units.example/mcp"}],
}


def _files(tmp_path, server=SERVER, tools=TOOLS, indent=2):
    s, t = tmp_path / "server.json", tmp_path / "tools.json"
    s.write_text(json.dumps(server, indent=indent) + "\n")
    t.write_text(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"tools": tools}}))
    return s, t


def _block(path):
    return json.loads(path.read_text())["_meta"][PUBLISHER_PROVIDED][FIELD]


def test_write_puts_the_digest_where_histor_reads_it(tmp_path, capsys):
    s, t = _files(tmp_path)
    assert main([str(s), "--tools", str(t), "--write"]) == 0
    assert "added: " + DIGEST in capsys.readouterr().out
    server = json.loads(s.read_text())
    assert _block(s) == {"mtl": "1", "sets": [{"digest": DIGEST, "count": 2}]}
    assert declared_tool_sets(server) == ([{"digest": DIGEST, "count": 2}], [], None)
    # Everything else in the file is as it was, in the same order and indentation.
    assert list(server)[:5] == list(SERVER) and s.read_text().startswith('{\n  "$schema"')
    assert s.read_text().endswith("}\n")


def test_the_readme_badge_printed_is_the_one_of_the_page_histor_gives_the_entry(tmp_path, capsys):
    """A publisher gets the line to paste; the id in it is the id HISTOR computes for the same name and endpoint."""
    from histor.registry import target_id

    server = {**SERVER, "packages": [{"registryType": "pypi", "identifier": "units-mcp", "transport": {"type": "stdio"}}],
              "remotes": [*SERVER["remotes"], {"type": "sse", "url": "https://units.example/sse"}]}
    s, t = _files(tmp_path, server=server)
    assert main([str(s), "--tools", str(t), "--write"]) == 0
    out = capsys.readouterr().out
    remote, package = target_id("io.github.example/units", "https://units.example/mcp"), target_id("io.github.example/units", "pypi:units-mcp")
    for tid in (remote, package):
        assert (f"  [![MCP tool definitions on HISTOR](https://histor.modelmarket.dev/badge/{tid}.svg)]"
                f"(https://histor.modelmarket.dev/s/{tid})") in out
    # The sse remote is listed by HISTOR and never read: no badge is offered for it.
    assert out.count("/badge/") == 2
    assert out.index("README badge") < out.index("wrote ")


def test_without_write_nothing_changes_and_the_block_is_printed(tmp_path, capsys):
    s, t = _files(tmp_path)
    before = s.read_text()
    assert main([str(s), "--tools", str(t)]) == 0
    out = capsys.readouterr().out
    assert s.read_text() == before
    assert json.loads(out[out.index("{"):]) == {FIELD: {"mtl": "1", "sets": [{"digest": DIGEST, "count": 2}]}}


def test_a_second_run_is_unchanged_and_check_passes(tmp_path, capsys):
    s, t = _files(tmp_path)
    main([str(s), "--tools", str(t), "--write"])
    written = s.read_text()
    assert main([str(s), "--tools", str(t), "--write"]) == 0
    assert "unchanged: " in capsys.readouterr().out and s.read_text() == written
    assert main([str(s), "--tools", str(t), "--check"]) == 0
    assert capsys.readouterr().out.startswith("declared: " + DIGEST)


def test_check_fails_when_the_server_serves_another_set(tmp_path, capsys):
    s, t = _files(tmp_path)
    main([str(s), "--tools", str(t), "--write"])
    capsys.readouterr()
    t.write_text(json.dumps({"tools": MORE}))
    assert main([str(s), "--tools", str(t), "--check"]) == 1
    assert capsys.readouterr().out.startswith("NOT declared: " + MORE_DIGEST)
    # Writing again replaces the set (same condition: none), not adds a second one.
    assert main([str(s), "--tools", str(t), "--write"]) == 0
    assert _block(s)["sets"] == [{"digest": MORE_DIGEST, "count": 3}]


def test_sets_under_other_conditions_and_the_file_pointer_stay(tmp_path):
    other = {"digest": MORE_DIGEST, "count": 3, "when": "the runner is installed"}
    server = {**SERVER, "_meta": {PUBLISHER_PROVIDED: {"tool": "mcp-publisher", FIELD: {
        "mtl": "1", "sets": [other], "url": "https://example.github.io/tool-sets.json"}}}}
    s, t = _files(tmp_path, server)
    assert main([str(s), "--tools", str(t), "--write", "--when", "no runner"]) == 0
    provided = json.loads(s.read_text())["_meta"][PUBLISHER_PROVIDED]
    assert provided["tool"] == "mcp-publisher"
    assert provided[FIELD] == {"mtl": "1", "sets": [other, {"digest": DIGEST, "count": 2, "when": "no runner"}],
                               "url": "https://example.github.io/tool-sets.json"}
    assert main([str(s), "--tools", str(t), "--write", "--when", "no runner", "--only"]) == 0
    assert _block(s)["sets"] == [{"digest": DIGEST, "count": 2, "when": "no runner"}]


def test_a_tools_name_list_that_has_fallen_behind_is_named_not_changed(tmp_path, capsys):
    server = {**SERVER, "_meta": {PUBLISHER_PROVIDED: {"tools": ["convert", "list_units"]}}}
    s, t = _files(tmp_path, server, MORE)
    assert main([str(s), "--tools", str(t), "--write"]) == 0
    out = capsys.readouterr().out
    assert 'note: served but not in your "tools" list: rates' in out
    assert json.loads(s.read_text())["_meta"][PUBLISHER_PROVIDED]["tools"] == ["convert", "list_units"]


def test_a_tab_indented_file_stays_tab_indented(tmp_path):
    s, t = _files(tmp_path, indent="\t")
    main([str(s), "--tools", str(t), "--write"])
    assert s.read_text().startswith('{\n\t"$schema"')


@pytest.mark.parametrize("server_text,code", [("not json", 2), ("[1]", 2)])
def test_an_unreadable_server_json_is_exit_2(tmp_path, server_text, code):
    s, t = _files(tmp_path)
    s.write_text(server_text)
    assert main([str(s), "--tools", str(t)]) == code


def test_no_source_and_an_incomplete_list_are_exit_2(tmp_path, capsys):
    s, t = _files(tmp_path)
    assert main([str(s)]) == 2
    t.write_text(json.dumps({"result": {"resultType": "input_required", "tools": []}}))
    assert main([str(s), "--tools", str(t)]) == 2
    assert "incomplete" in capsys.readouterr().err


def test_the_histor_command_dispatches_to_declare(tmp_path):
    s, t = _files(tmp_path)
    assert histor_main(["declare", str(s), "--tools", str(t), "--check"]) == 1
