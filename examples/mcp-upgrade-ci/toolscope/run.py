#!/usr/bin/env python3
"""Run the Google Ads ToolScope demo or combine the two checks for your own snapshots."""

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

HISTOR_SHA = "ff4bb51b19f8446c9d30fb6e5fb5f75a91252a00d7cebe67829eac508a376ef7"
TOOLSCOPE_SHA = "24bfc5bb8eca70bb798f10af71bede6e8a376d605a9515e60b4f16e5b9cf489d"
HISTOR_ROOT = "mcp-upgrade-ci-google-ads"
TOOLSCOPE_ROOT = "ToolScope-v0.3.1-offline-kit"
COMPARATOR = "compare-tool-baselines.mjs"
FIXTURES = ("old-1.json", "old-2.json", "new.json")
SIZE_LIMIT = 16 * 1024 * 1024
CHILD_ENV = {"PATH": os.defpath}


def read_bounded(path):
    with path.open("rb") as handle:
        data = handle.read(SIZE_LIMIT + 1)
    if len(data) > SIZE_LIMIT:
        raise ValueError(f"{path.name} exceeds 16 MiB")
    return data


def unpack_members(path, checksum, root, members, dest):
    data = read_bounded(path)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    with ZipFile(io.BytesIO(data)) as archive:
        for member in members:
            target = dest / member
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(f"{root}/{member}"))


def node_runner(executable):
    node = shutil.which(executable)
    if not node:
        raise ValueError("Node.js 24 or later is required. Select it with --node.")
    check = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10, env=CHILD_ENV)
    version = check.stdout.strip().removeprefix("v").partition(".")[0]
    if check.returncode or not version.isdigit() or int(version) < 24:
        raise ValueError("Node.js 24 or later is required. Select it with --node.")
    return str(Path(node).resolve())


def run_json(args, work, name, codes):
    result = subprocess.run(args, cwd=work, env=CHILD_ENV, capture_output=True, text=True, timeout=35)
    if result.returncode not in codes:
        raise ValueError(f"{name} exited with code {result.returncode}")
    report = json.loads(result.stdout)
    if not isinstance(report, dict):
        raise ValueError(f"{name} returned an invalid report")
    return result.returncode, report


def export_toolscope(source, dest):
    # HISTOR first validates the snapshots. This projection keeps the original tool definitions.
    data = json.loads(source.read_text(encoding="utf-8"))
    evidence = data.get("evidence")
    captured = evidence.get("observedAt") if isinstance(evidence, dict) else None
    if not isinstance(captured, str):
        raise ValueError(f"{source.name} needs evidence.observedAt with a timezone")
    iso_time = captured[:-1] + "+00:00" if captured.endswith("Z") else captured
    if datetime.fromisoformat(iso_time).utcoffset() is None:
        raise ValueError(f"{source.name} needs evidence.observedAt with a timezone")
    definitions = {
        tool["name"]: json.dumps(tool, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for tool in data["tools"]
    }
    payload = {"format": "toolscope.schema/v1", "server": data["subject"],
               "capturedAt": captured, "definitions": definitions}
    dest.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")


def scope_compare(node, work, left, right):
    code, report = run_json([node, "--permission", f"--allow-fs-read={work}", str(work / "scripts" / COMPARATOR),
                             str(left), str(right)], work, "ToolScope", (0, 1))
    if (report.get("format") != "toolscope.comparison/v1" or report.get("matched") is not (code == 0)
            or not isinstance(report.get("changes"), list) or bool(report["changes"]) != bool(code)):
        raise ValueError("ToolScope returned an inconsistent comparison")
    return {"exit": code, **report}


def run_checks(node, work, paths):
    code, histor = run_json([sys.executable, "-S", "-B", str(work / "check_upgrade.py"),
                             "compare", *map(str, paths)], work, "HISTOR", (0, 1, 2))
    result = {"exit": code, "histor": {"exit": code, **histor}}
    if code == 2:
        return result
    converted = [work / f"scope-{i}.json" for i in range(len(paths))]
    for source, target in zip(paths, converted, strict=True):
        export_toolscope(source, target)
    baseline, repeat, candidate = converted
    control = scope_compare(node, work, baseline, repeat)
    result["toolscope_old_vs_old"] = control
    if control["exit"]:
        result.update(exit=2, status="unstable_toolscope_baseline")
        return result
    release = scope_compare(node, work, baseline, candidate)
    result.update(exit=max(code, release["exit"]), toolscope_old_vs_candidate=release)
    return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--toolscope-kit", required=True, type=Path, help="official ToolScope v0.3.1 offline ZIP")
    cli.add_argument("--histor-kit", type=Path, default=Path(__file__).with_name(f"{HISTOR_ROOT}-v1.zip"))
    cli.add_argument("--node", default="node", help="Node.js 24+ executable")
    modes = cli.add_subparsers(dest="mode", required=True)
    modes.add_parser("demo", help="require the two expected outcomes on the known Google Ads captures")
    compare = modes.add_parser("compare", help="run both checks on three saved observations")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("repeat", type=Path)
    compare.add_argument("candidate", type=Path)
    args = cli.parse_args(argv)
    try:
        with TemporaryDirectory(prefix="histor-toolscope-") as temporary:
            work = Path(temporary).resolve()
            unpack_members(args.histor_kit, HISTOR_SHA, HISTOR_ROOT,
                           ("check_upgrade.py", "tool_set_digest.py", *(f"fixtures/{name}" for name in FIXTURES)), work)
            unpack_members(args.toolscope_kit, TOOLSCOPE_SHA, TOOLSCOPE_ROOT, (f"scripts/{COMPARATOR}",), work)
            paths = [work / "fixtures" / name for name in FIXTURES]
            if args.mode == "compare":
                for original, copy in zip((args.baseline, args.repeat, args.candidate), paths, strict=True):
                    copy.write_bytes(read_bounded(original))
            result = run_checks(node_runner(args.node), work, paths)
    except (OSError, ValueError, KeyError, BadZipFile, RecursionError, subprocess.TimeoutExpired) as error:
        result = {"exit": 2, "status": "invalid_input", "detail": str(error)}
    if args.mode == "demo":
        histor = result.get("histor", {})
        expected = {"protocolVersion": {"before": "2024-11-05", "after": "2026-07-28"}}
        passed = (result["exit"] == 1 and histor.get("changes") == expected
                  and histor["baseline"]["toolCount"] == histor["candidate"]["toolCount"] == 21
                  and result["toolscope_old_vs_old"]["matched"] and result["toolscope_old_vs_candidate"]["matched"])
        result.update(demo_passed=passed)
        status = 0 if passed else 2 if result["exit"] == 2 else 1
    else:
        status = result["exit"]
    print(json.dumps(result, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
