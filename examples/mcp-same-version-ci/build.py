#!/usr/bin/env python3
"""Build the public ZIP of this example, byte for byte the same on every run.

LICENSE-HISTOR is a copy kept here: the GitHub mirror writes its own LICENSE at the root, and the ZIP must not differ there.
"""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
DESTINATION = HERE.parents[1] / "docs/landing/assets/mcp-same-version-ci-v1.zip"
NAMES = ("README.md", "same_version.py", "workflow.yml", "fixtures/release-1.json", "fixtures/release-2.json", "fixtures/today.json",
         "LICENSE-HISTOR")


def build(output: Path) -> None:
    files = {name: (HERE / name).read_bytes() for name in NAMES}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())).encode("utf-8")
    with ZipFile(output, "w") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"mcp-same-version-ci/{name}", (2026, 12, 30, 0, 0, 0))
            entry.external_attr = (0o100755 if name == "same_version.py" else 0o100644) << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=DESTINATION)
    args = cli.parse_args()
    build(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
