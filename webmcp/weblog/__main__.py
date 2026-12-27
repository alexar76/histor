"""``python -m weblog take|build|check`` on the signing host. Never opens a site."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from weblog.book import Book, Refused
from weblog.pages import build


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m weblog")
    ap.add_argument("--book", type=Path, default=Path("/book"))
    sub = ap.add_subparsers(dest="what", required=True)
    sub.add_parser("take", help="append one readings file to the log").add_argument("file", type=Path)
    sub.add_parser("build", help="sign the head and write the public files").add_argument("out", type=Path)
    sub.add_parser("check", help="replay the log against the signed head")
    args = ap.parse_args(argv)
    book = Book.open(args.book)
    if args.what == "take":
        try:
            print(json.dumps(book.take(args.file.read_bytes())))
        except Refused as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 3
    elif args.what == "build":
        if args.out.exists() and any(args.out.iterdir()):
            print(f"{args.out} is not empty", file=sys.stderr)
            return 2
        print(json.dumps(build(book, args.out)))
    else:
        for _, entry in book.history().items():
            for _, row in entry:
                if "toolSet" in row:
                    book.tool_set(row["toolSet"])
        print(json.dumps({"entries": book.size, "root": book.root_at(book.size).hex()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
