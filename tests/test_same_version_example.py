"""The author's check of examples/mcp-same-version-ci: a real stdio exchange with a small server, no network."""

import importlib.util
import json
import sys
import textwrap
from pathlib import Path
from zipfile import ZipFile

import pytest

KIT = Path(__file__).parents[1] / "examples" / "mcp-same-version-ci"
SPEC = importlib.util.spec_from_file_location("same_version", KIT / "same_version.py")
kit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(kit)

# A server as an SDK would write it: a log line on stdout, a notification of its own, two pages of tools.
SERVER = textwrap.dedent('''
    import json, sys
    TOOLS = json.loads(sys.argv[1])
    print("starting acme-notes", flush=True)
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m:
            continue
        if m["method"] == "initialize":
            print(json.dumps({"jsonrpc": "2.0", "method": "notifications/message", "params": {"level": "info", "data": "hello"}}), flush=True)
            out = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "acme-notes", "version": "0.1.0"}}
        elif m["method"] == "tools/list":
            first = not m.get("params", {}).get("cursor")
            out = {"tools": TOOLS[:1], "nextCursor": "page-2"} if first and len(TOOLS) > 1 else {"tools": TOOLS[1:] if len(TOOLS) > 1 else TOOLS}
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "Method not found"}}), flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": out}), flush=True)
''')


def shot(name: str) -> dict:
    return json.loads((KIT / "fixtures" / name).read_text(encoding="utf-8"))


def start(tmp_path: Path, tools: list) -> list[str]:
    script = tmp_path / "server.py"
    script.write_text(SERVER, encoding="utf-8")
    return [sys.executable, "-I", str(script), json.dumps(tools)]


def test_the_bundled_demo_passes(capsys):
    assert kit.main(["demo"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["demo_passed"] is True
    assert report["release_day_and_today"]["librariesMoved"][1] == {"name": "mcp", "from": "1.26.0", "to": "2.4.1"}
    assert "description: changed" in report["release_day_and_today"]["changes"]["changed"]["read_note"]


def test_capture_reads_every_page_and_records_what_the_install_resolved(tmp_path, capsys):
    site = tmp_path / "fresh"
    for folder in ("mcp-2.4.1.dist-info", "pydantic_core-2.41.5.dist-info", "requests-2.33.0.dist-info"):
        (site / folder).mkdir(parents=True)
    (site / "node_modules").mkdir()
    (site / "node_modules" / ".package-lock.json").write_text(json.dumps({"packages": {
        "node_modules/zod": {"version": "3.25.76"}, "node_modules/express": {"version": "5.1.0"}}}), encoding="utf-8")
    tools = shot("today.json")["tools"]
    out = tmp_path / "today.json"
    code = kit.main(["capture", "--subject", "pypi:acme-notes-mcp", "--release", "0.1.0", "--site", str(site), "--out", str(out),
                     "--", *start(tmp_path, tools)])
    assert code == 0 and json.loads(capsys.readouterr().out)["tools"] == 2
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["tools"] == tools and saved["protocolVersion"] == "2025-06-18" and saved["complete"] is True
    assert saved["serverInfo"] == {"name": "acme-notes", "version": "0.1.0"}
    assert saved["libraries"] == {"mcp": "2.4.1", "pydantic-core": "2.41.5", "zod": "3.25.76"}


def test_a_fresh_capture_is_compared_with_the_release_day(tmp_path, capsys):
    release = [KIT / "fixtures" / "release-1.json", KIT / "fixtures" / "release-2.json"]
    for name, expected in (("release-1.json", 0), ("today.json", 1)):
        fresh = tmp_path / f"fresh-{name}"
        assert kit.main(["capture", "--subject", "pypi:acme-notes-mcp", "--release", "0.1.0", "--out", str(fresh),
                         "--", *start(tmp_path, shot(name)["tools"])]) == 0
        capsys.readouterr()
        assert kit.main(["compare", *map(str, release), str(fresh)]) == expected
        report = json.loads(capsys.readouterr().out)
        assert report["status"] == ("changed" if expected else "same")
        assert "librariesMoved" not in report, "captured without --site: which libraries moved is not known"


def test_release_captures_that_disagree_prove_nothing(tmp_path, capsys):
    other = shot("release-2.json")
    other["tools"][0]["description"] += " Checked 3 notes."
    path = tmp_path / "release-2.json"
    path.write_text(json.dumps(other), encoding="utf-8")
    assert kit.main(["compare", str(KIT / "fixtures" / "release-1.json"), str(path), str(KIT / "fixtures" / "today.json")]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "unstable_release_captures"


@pytest.mark.parametrize("edit, why", [
    ({"release": "0.2.0"}, "different releases"),
    ({"subject": "pypi:other"}, "different subjects"),
    ({"complete": False}, "complete snapshot"),
    ({"tools": [{"name": "a"}, {"name": "a"}]}, "listed twice"),
])
def test_input_that_cannot_be_used_is_exit_2(tmp_path, capsys, edit, why):
    path = tmp_path / "today.json"
    path.write_text(json.dumps({**shot("today.json"), **edit}), encoding="utf-8")
    assert kit.main(["compare", str(KIT / "fixtures" / "release-1.json"), str(KIT / "fixtures" / "release-2.json"), str(path)]) == 2
    assert why in json.loads(capsys.readouterr().out)["detail"]


def test_a_server_that_does_not_answer_is_exit_2_not_an_empty_list(tmp_path, capsys):
    quiet = tmp_path / "quiet.py"
    quiet.write_text("import sys\nsys.exit(3)\n", encoding="utf-8")
    out = tmp_path / "x.json"
    assert kit.main(["capture", "--subject", "pypi:x", "--release", "1", "--out", str(out), "--", sys.executable, "-I", str(quiet)]) == 2
    assert "exited before it answered initialize" in json.loads(capsys.readouterr().out)["detail"] and not out.exists()
    asleep = tmp_path / "asleep.py"
    asleep.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    assert kit.main(["capture", "--subject", "pypi:x", "--release", "1", "--seconds", "1", "--out", str(out), "--", sys.executable, "-I", str(asleep)]) == 2
    assert "no answer to initialize in time" in json.loads(capsys.readouterr().out)["detail"]
    assert kit.main(["capture", "--subject", "pypi:x", "--release", "1", "--out", str(out), "--", str(tmp_path / "no-such-program")]) == 2
    assert kit.main(["capture", "--subject", "pypi:x", "--release", "1", "--out", str(out)]) == 2


def test_the_public_zip_is_what_build_py_makes(tmp_path):
    spec = importlib.util.spec_from_file_location("same_version_build", KIT / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    fresh = tmp_path / "kit.zip"
    build.build(fresh)
    published = build.DESTINATION
    assert published.is_file() and published.read_bytes() == fresh.read_bytes(), "run examples/mcp-same-version-ci/build.py"
    with ZipFile(fresh) as archive:
        names = set(archive.namelist())
        assert {"mcp-same-version-ci/README.md", "mcp-same-version-ci/same_version.py", "mcp-same-version-ci/workflow.yml",
                "mcp-same-version-ci/fixtures/today.json", "mcp-same-version-ci/LICENSE-HISTOR", "mcp-same-version-ci/SHA256SUMS"} <= names
        archive.extractall(tmp_path / "unpacked")
    # The archive on its own, as a reader has it.
    import subprocess
    run = subprocess.run([sys.executable, "-I", "same_version.py", "demo"], cwd=tmp_path / "unpacked" / "mcp-same-version-ci",
                         capture_output=True, text=True, timeout=60, check=False)
    assert run.returncode == 0 and json.loads(run.stdout)["demo_passed"] is True
