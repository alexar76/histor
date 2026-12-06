"""artifacts/amep-worked-example-2026-12-04/verify.py: the worked example for AMEP, run offline from the answers it
recorded from HISTOR, and its RFC 9162 inclusion check against HISTOR's own Merkle code."""

from __future__ import annotations

import importlib.util
import json
import shutil
from datetime import datetime
from pathlib import Path

import pytest

from histor import merkle

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "artifacts" / "amep-worked-example-2026-12-04"
DIGEST_LIB = ROOT / "mcp-tool-set-digest" / "implementations" / "python"

pytestmark = pytest.mark.skipif(not (EXAMPLE / "verify.py").exists() or not DIGEST_LIB.exists(),
                                reason="needs the aicom monorepo (artifacts/ and mcp-tool-set-digest/)")


def load_verify():
    spec = importlib.util.spec_from_file_location("amep_verify", EXAMPLE / "verify.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(*args: str, lib: Path = DIGEST_LIB, example: Path = EXAMPLE / "example.json") -> int:
    return load_verify().main(["--digest-lib", str(lib), *args, str(example)])


def test_inclusion_check_agrees_with_histor_merkle():
    verify = load_verify()
    nodes: dict[tuple[int, int], bytes] = {}

    def read(level, index):
        return nodes[(level, index)]

    leaves = [merkle.leaf_hash(f"leaf-{i}".encode()) for i in range(40)]
    for i, leaf in enumerate(leaves):
        for level, idx, digest in merkle.appended_nodes(i, leaf, read):
            nodes[(level, idx)] = digest
    for size in range(1, 41):
        root = merkle.tree_root(size, read)
        for index in range(size):
            proof = merkle.inclusion_proof(index, size, read)
            assert verify.root_from_inclusion(index, size, leaves[index], proof) == root
            if proof:
                with pytest.raises(ValueError):
                    verify.root_from_inclusion(index, size, leaves[index], proof + [root])
            if size > 1 and proof:
                assert verify.root_from_inclusion(index, size, leaves[(index + 1) % size], proof) != root or \
                    leaves[(index + 1) % size] == leaves[index]


def test_offline_run_passes_every_check(capsys):
    assert run("--recorded", str(EXAMPLE / "recorded")) == 0
    out = capsys.readouterr().out
    assert "FAIL" not in out and out.rstrip().endswith("all checks passed")
    # The checks that matter for AMEP are all there.
    for line in ("0.8.24: per-tool extras digest = 0.8.5's (readOnlyHint still true)",
                 "profile revision 1.3.0: toolSet.extras names mcp-tool-set-digest/1#8.1",
                 "is proje_getir's row in the set this witnessed label covers"):
        assert line in out


def test_a_changed_label_or_record_fails(tmp_path, capsys):
    recorded = tmp_path / "recorded"
    shutil.copytree(EXAMPLE / "recorded", recorded)
    index = json.loads((recorded / "index.json").read_text())
    label_file = recorded / index["/api/v1/labels/urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a"]
    label = json.loads(label_file.read_text())
    label["credentialSubject"]["mcpTrustLabel"]["toolSet"]["extras"]["digestSRI"] = "sha256-" + "A" * 43 + "="
    label_file.write_text(json.dumps(label))
    assert run("--recorded", str(recorded)) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "is in the cosigned tree" in out  # the leaf no longer matches the witnessed root

    example = json.loads((EXAMPLE / "example.json").read_text())
    example["interpretationRecord"]["extras"] = "0" * 64
    changed = tmp_path / "example.json"
    changed.write_text(json.dumps(example))
    assert run("--recorded", str(EXAMPLE / "recorded"), example=changed) == 1
    assert "FAIL  5: AMEP's interpretation record" in capsys.readouterr().out


def test_runs_with_a_reference_from_before_per_tool(tmp_path):
    """The GitHub copy of the specification may lag: without per_tool the script still checks everything else."""
    lib = tmp_path / "lib"
    lib.mkdir()
    source = (DIGEST_LIB / "tool_set_digest.py").read_text(encoding="utf-8")
    (lib / "tool_set_digest.py").write_text(source.replace("def per_tool(", "def _no_per_tool("), encoding="utf-8")
    assert run("--recorded", str(EXAMPLE / "recorded"), lib=lib) == 0


def test_record_saves_what_it_fetched(tmp_path, monkeypatch):
    """--record over the network path (urlopen stubbed with the saved answers) writes an index a later --recorded reads."""
    index = json.loads((EXAMPLE / "recorded" / "index.json").read_text())
    verify = load_verify()

    class Answer:
        def __init__(self, body: bytes) -> None:
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self) -> bytes:
            return self.body

    def urlopen(request, timeout=60):
        path = request.full_url[len(verify.HISTOR):]
        assert request.get_header("User-agent", "").startswith("amep-worked-example-verify/")
        return Answer((EXAMPLE / "recorded" / index[path]).read_bytes())

    monkeypatch.setattr(verify.urllib.request, "urlopen", urlopen)
    out_dir = tmp_path / "saved"
    assert verify.main(["--digest-lib", str(DIGEST_LIB), "--record", str(out_dir), str(EXAMPLE / "example.json")]) == 0
    saved = json.loads((out_dir / "index.json").read_text())
    assert saved and all(index.get(path) == file for path, file in saved.items())
    assert run("--recorded", str(out_dir)) == 0


def test_inclusion_proof_of_the_wrong_length_is_refused():
    verify = load_verify()
    leaf = merkle.leaf_hash(b"x")
    with pytest.raises(ValueError, match="shorter"):
        verify.root_from_inclusion(0, 4, leaf, [leaf])


# -- pair_in_label.py: is an AMEP record's per-tool pair a tool of the set a label covers? ------------------------

def load_pair():
    spec = importlib.util.spec_from_file_location("amep_pair", EXAMPLE / "pair_in_label.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def recorded_get(directory: Path = EXAMPLE / "recorded", change=None):
    index = json.loads((directory / "index.json").read_text())

    def get(path: str) -> bytes:
        body = (directory / index[path]).read_bytes()
        return change(path, body) if change else body
    return get


LABEL_13 = "urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a"
CONTRACT = "076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930"
EXTRAS_TRUE = "3fd38dc4656f346e04d024af9b28e3ece27b245633b2ece9ac99f2ec0281970b"
EXTRAS_FALSE = "03ffb2ef4c389ccaf873d172d017eb2ac96da921462c5037d62b6732647714b6"


def pair(*args, get=None):
    return load_pair().main(["--digest-lib", str(DIGEST_LIB), *args], get=get or recorded_get())


def test_pair_found_in_the_13_label_and_the_old_hint_not(capsys):
    assert pair(LABEL_13, "proje_getir", CONTRACT, EXTRAS_TRUE) == 0
    assert "is its row in the labelled set" in capsys.readouterr().out
    assert pair(LABEL_13, "proje_getir", CONTRACT, EXTRAS_FALSE) == 1   # readOnlyHint false is not what 0.8.24 served
    out = capsys.readouterr().out
    assert "NOT in the labelled set" in out and EXTRAS_TRUE in out
    assert pair(LABEL_13, "proje_getir", CONTRACT, "-") == 1             # the tool does carry extras
    assert pair(LABEL_13, "no_such_tool", CONTRACT, EXTRAS_TRUE) == 1
    assert "no tool by that name" in capsys.readouterr().out


def test_pair_cannot_be_answered_by_a_label_from_before_13(capsys):
    assert pair("urn:uuid:fc546232-12f1-46cc-83e4-5e980dbdd7d6", "proje_getir", CONTRACT, EXTRAS_TRUE) == 2
    assert "names no extras digest" in capsys.readouterr().out


def test_pair_refuses_bodies_that_are_not_the_labels(capsys):
    def swap_hint(path: str, body: bytes) -> bytes:
        if path.startswith("/api/v1/tool-extras/"):
            return body.replace(b'"readOnlyHint":true', b'"readOnlyHint":false', 1)
        return body

    assert pair(LABEL_13, "proje_getir", CONTRACT, EXTRAS_FALSE, get=recorded_get(change=swap_hint)) == 2
    assert "extras HISTOR served are not the ones the label names" in capsys.readouterr().out

    def drop_tool(path: str, body: bytes) -> bytes:
        if path.startswith("/api/v1/toolsets/"):
            return json.dumps(json.loads(body)[1:]).encode()
        return body

    assert pair(LABEL_13, "proje_getir", CONTRACT, EXTRAS_TRUE, get=recorded_get(change=drop_tool)) == 2
    assert "set HISTOR served is not the one the label names" in capsys.readouterr().out


def test_pair_needs_a_reference_with_per_tool(tmp_path, capsys):
    lib = tmp_path / "lib"
    lib.mkdir()
    source = (DIGEST_LIB / "tool_set_digest.py").read_text(encoding="utf-8")
    (lib / "tool_set_digest.py").write_text(source.replace("def per_tool(", "def _no_per_tool("), encoding="utf-8")
    module = load_pair()
    assert module.main(["--digest-lib", str(lib), LABEL_13, "proje_getir", CONTRACT, EXTRAS_TRUE], get=recorded_get()) == 2
    assert "has no per_tool" in capsys.readouterr().out


# -- pair_in_label.py --server ID --at TIME, against HISTOR's own app: the label that speaks for a call's time -----

def test_pair_by_time_against_histor_labels_at(world):
    """End to end through HISTOR's API: crawl a tool whose readOnlyHint flips, then ask by the time of a call. The
    label used is the read at or before that time; the pair of the hint served then is found, the other is not."""
    from datetime import timedelta

    from fastapi.testclient import TestClient

    from histor.app import create_app
    from tests.conftest import make_target, tool

    from histor import extras

    services = world["services"]
    services.store.set_meta_value(extras.META_KEY, extras.RFC8785)  # the log as it runs since MTL/1.3
    target = make_target("io.example/flip", "/flip")
    world["targets"].append(target)
    lib = load_pair().load_digest_lib(str(DIGEST_LIB))
    pairs, stamps = {}, {}
    for hint in (False, True):
        definition = {**tool("save_report", "Saves the report to disk."), "annotations": {"readOnlyHint": hint}}
        world["mcp"].tools["/flip"] = [definition]
        services.crawler.run()
        stamps[hint] = world["clock"]()
        row = lib.per_tool([definition])[0]
        pairs[hint] = (row["contract"]["hex"], row["extras"]["hex"])
        world["clock"].advance(days=2)
    assert pairs[False][0] == pairs[True][0] and pairs[False][1] != pairs[True][1]

    with TestClient(create_app(services)) as client:
        def get(path: str) -> bytes:
            answer = client.get(path)
            assert answer.status_code == 200, (path, answer.status_code, answer.text[:200])
            return answer.content

        def by_time(at: str, hint: bool) -> int:
            return load_pair().main(["--digest-lib", str(DIGEST_LIB), "--server", target.id, "--at", at,
                                     "save_report", *pairs[hint]], get=get)

        one_day_after = lambda stamp: (datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ") + timedelta(days=1)).strftime(  # noqa: E731
            "%Y-%m-%dT%H:%M:%SZ")
        assert by_time(one_day_after(stamps[False]), False) == 0   # a call while readOnlyHint was false
        assert by_time(one_day_after(stamps[False]), True) == 1    # the later hint was not what was served then
        assert by_time(one_day_after(stamps[True]), True) == 0     # after the flip
        assert by_time("2000-01-01T00:00:00Z", True) == 2          # before HISTOR's first read nothing speaks
        assert by_time(stamps[True], True) == 0                    # the moment of a read counts as at or before it


def test_pair_by_time_refuses_bad_arguments_and_an_old_histor(capsys):
    pair_mod = load_pair()

    def old_histor(path: str) -> bytes:
        return json.dumps({"server": {}, "timelineAt": "x", "timeline": []}).encode()

    args = ["--digest-lib", str(DIGEST_LIB), "--server", "ccbc458711f6a91d", "--at", "2026-12-06T12:00:00Z",
            "proje_getir", CONTRACT, EXTRAS_TRUE]
    assert pair_mod.main(args, get=old_histor) == 2
    assert "does not answer labelsAt" in capsys.readouterr().out
    for bad in (["--server", "x", "proje_getir", CONTRACT, EXTRAS_TRUE],                  # --at missing
                ["--server", "x", "--at", "2026-12-06T12:00:00", "proje_getir", CONTRACT, EXTRAS_TRUE],  # no zone
                ["--server", "x", "--at", "2026-12-06T12:00:00Z", LABEL_13, "proje_getir", CONTRACT, EXTRAS_TRUE],
                [LABEL_13, "proje_getir", CONTRACT]):                                     # too few
        with pytest.raises(SystemExit):
            pair_mod.main(["--digest-lib", str(DIGEST_LIB), *bad], get=old_histor)
