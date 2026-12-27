#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the vectors with proofbundle 7.0.0, the library of test-vectors/point-in-time (#10).

Usage: python3 check_proofbundle.py [suite-dir]

It compares the cosignatures, their times, the log signature and all consistency proofs with expected.json. Its
verify_inclusion takes the bytes of the entry, so the two entries kept only as leaf hashes are left to check.py.
"""
import json
import pathlib
import sys

import proofbundle
from proofbundle import checkpoint as cp
from proofbundle import merkle

suite = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent
facts = bad = 0


def same(what, got, want):
    global facts, bad
    facts += 1
    if got != want:
        bad += 1
        print("DIFFERS", what, got, want)


def raw(proof):
    return [bytes.fromhex(h) for h in proof]


for v in json.loads((suite / "manifest.json").read_text())["vectors"]:
    d = suite / v["dir"]
    ev, ex = (json.loads((d / n).read_text()) for n in ("evidence.json", "expected.json"))
    rows = {r["file"]: r for r in ex["views"]}
    keys, log = (d / "witnesses.vkeys").read_text().split(), (d / "log.vkey").read_text().strip()
    for f, r in rows.items():
        if f.endswith(".txt"):
            note = (d / f).read_text(encoding="utf-8")
            for k in keys:
                c, name = cp.verify_cosignature(note, k), k.split("+")[0]
                same((v["id"], f, name), (bool(c["ok"]), c["timestamp"]), (True, r["witness_times"][name]))
        if ev["entry_file"] and f in ev["inclusion_proofs"]:
            got = merkle.verify_inclusion((d / "entry.json").read_bytes(), ev["entry_index"], r["tree_size"],
                                          raw(ev["inclusion_proofs"][f]), bytes.fromhex(r["root"]))
            same((v["id"], f, "inclusion"), bool(got), r["inclusion_verified"])
    w = cp.verify_witnessed_checkpoint((d / "current.txt").read_text(encoding="utf-8"), log, keys, threshold=len(keys))
    same((v["id"], "current.txt log signature, size, root"), (bool(w["log_ok"]), w["tree_size"], w["root"].hex()),
         (True, rows["current.txt"]["tree_size"], rows["current.txt"]["root"]))
    for k, p in ev["consistency_proofs"].items():
        a, b = (rows[x] for x in k.split(" -> "))
        got = merkle.verify_consistency(a["tree_size"], b["tree_size"], raw(p), bytes.fromhex(a["root"]), bytes.fromhex(b["root"]))
        same((v["id"], k), bool(got), a["consistent_with_current"] if b["file"] == "current.txt" else b["extends_witnessed_checkpoint"])
print(f"proofbundle {proofbundle.__version__}: {facts} facts compared, {bad} differ")
sys.exit(1 if bad or not facts else 0)
