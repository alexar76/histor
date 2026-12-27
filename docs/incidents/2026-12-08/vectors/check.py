#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the vectors of the log fork of 8 December 2026.

Usage: python3 check.py [suite-dir]      (exit 0 when every vector agrees with its expected.json)

Written from RFC 9162, C2SP signed-note, tlog-checkpoint and tlog-cosignature. Needs Python 3.9+ and the
`cryptography` package for Ed25519. It opens no network connection. README.md describes the fields.
"""
import base64
import hashlib
import json
import pathlib
import sys

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ED25519, COSIGNATURE_V1 = 0x01, 0x04


def signed(public_key, signature, message):
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, message)
        return True
    except InvalidSignature:
        return False


def read_vkey(text):
    name, key_id, key = text.strip().split("+", 2)
    raw = base64.b64decode(key, validate=True)
    if hashlib.sha256(name.encode() + b"\n" + raw).digest()[:4].hex() != key_id:
        raise ValueError(f"key id of {name} does not match its key")
    return {"name": name, "id": bytes.fromhex(key_id), "type": raw[0], "key": raw[1:]}


def read_note(text, log, witnesses):
    """A C2SP checkpoint. Signature lines of keys not given are ignored, as signed-note requires."""
    body, _, tail = text.partition("\n\n")
    body += "\n"
    origin, size, root = body.split("\n")[:3]
    if origin != log["name"]:
        raise ValueError("another log's checkpoint")
    log_signature, times = "not in the file", {}
    for line in tail.splitlines():
        _, name, value = line.split(" ")
        raw = base64.b64decode(value, validate=True)
        if (name, raw[:4]) == (log["name"], log["id"]):
            log_signature = "valid" if signed(log["key"], raw[4:], body.encode()) else "invalid"
        for w in witnesses:
            if (name, raw[:4]) == (w["name"], w["id"]):
                time = int.from_bytes(raw[4:12], "big")
                if signed(w["key"], raw[12:], f"cosignature/v1\ntime {time}\n{body}".encode()):
                    times[name] = time
    return {"tree_size": int(size), "root": base64.b64decode(root, validate=True), "log_signature": log_signature,
            "times": times, "authentic": log_signature != "invalid" and bool(times)}


def read_head(text, log):
    """A histor.sth/v1 tree head: Ed25519 by the log's key over the RFC 8785 form without `signature`."""
    head = json.loads(text)
    value = head.pop("signature")["value"]
    # Every member is an ASCII string or an integer, so sorted compact JSON is the RFC 8785 form.
    message = json.dumps(head, sort_keys=True, separators=(",", ":")).encode()
    ok = head["type"] == "histor.sth/v1" and signed(log["key"], base64.urlsafe_b64decode(value + "=="), message)
    return {"tree_size": head["treeSize"], "root": bytes.fromhex(head["rootHash"]), "times": {},
            "log_signature": "valid" if ok else "invalid", "log_time": head["timestamp"], "authentic": ok}


def node(left, right):
    return hashlib.sha256(b"\x01" + left + right).digest()


def included(leaf, index, size, proof, root):  # RFC 9162, section 2.1.3.2
    if index >= size:
        return False
    fn, sn, r = index, size - 1, leaf
    for p in proof:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            r = node(p, r)
            while fn and not fn & 1:
                fn, sn = fn >> 1, sn >> 1
        else:
            r = node(r, p)
        fn, sn = fn >> 1, sn >> 1
    return sn == 0 and r == root


def extends(first, second, proof):  # RFC 9162, section 2.1.4.2
    m, n = first["tree_size"], second["tree_size"]
    if m == n:
        return not proof and first["root"] == second["root"]
    if m > n or not proof:
        return False
    path = ([first["root"]] if m & (m - 1) == 0 else []) + proof
    fn, sn = m - 1, n - 1
    while fn & 1:
        fn, sn = fn >> 1, sn >> 1
    fr = sr = path[0]
    for c in path[1:]:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            fr, sr = node(c, fr), node(c, sr)
            while fn and not fn & 1:
                fn, sn = fn >> 1, sn >> 1
        else:
            sr = node(sr, c)
        fn, sn = fn >> 1, sn >> 1
    return sn == 0 and fr == first["root"] and sr == second["root"]


def evaluate(case):
    case = pathlib.Path(case)

    def text(name):
        return (case / name).read_text(encoding="utf-8")

    def hashes(proof):
        return [bytes.fromhex(h) for h in proof]

    ev = json.loads(text("evidence.json"))
    log = read_vkey(text("log.vkey"))
    witnesses = [read_vkey(line) for line in text("witnesses.vkeys").splitlines()]
    if log["type"] != ED25519 or any(w["type"] != COSIGNATURE_V1 for w in witnesses):
        raise ValueError("unexpected key type")
    leaf = bytes.fromhex(ev["entry_leaf_hash"])
    if ev["entry_file"] and hashlib.sha256(b"\x00" + (case / ev["entry_file"]).read_bytes()).digest() != leaf:
        raise ValueError("entry file does not hash to the leaf")
    views = {name: (read_note(text(name), log, witnesses) if name.endswith(".txt") else read_head(text(name), log))
             for name in [*ev["saved"], "current.txt"]}
    now, out = views["current.txt"], []
    for name, v in views.items():
        proof = ev["inclusion_proofs"].get(name)
        row = {"file": name, "tree_size": v["tree_size"], "root": v["root"].hex(), "log_signature": v["log_signature"],
               "witness_times": dict(sorted(v["times"].items(), key=lambda x: (x[1], x[0]))),
               "inclusion_verified": bool(v["authentic"] and proof is not None
                                          and included(leaf, ev["entry_index"], v["tree_size"], hashes(proof), v["root"]))}
        if name != "current.txt":
            row["consistent_with_current"] = extends(v, now, hashes(ev["consistency_proofs"][name + " -> current.txt"]))
        if name.startswith("head-"):
            row["extends_witnessed_checkpoint"] = extends(
                views["checkpoint-4419348.txt"], v, hashes(ev["consistency_proofs"]["checkpoint-4419348.txt -> " + name]))
        out.append(row)
    # Only a witnessed view gives a time. For a quorum of k, the bound is the k-th earliest cosignature.
    bounds = {}
    for row in out:
        if row["inclusion_verified"]:
            for k, time in enumerate(sorted(row["witness_times"].values()), 1):
                if str(k) not in bounds or time < bounds[str(k)]["time"]:
                    bounds[str(k)] = {"time": time, "file": row["file"]}
    return {
        "views": out,
        "not_after": {"basis": "witness cosignature", "by_quorum": bounds} if bounds else None,
        "not_before": ({"time": ev["service_registration_time"], "basis": "service claim"}
                       if ev["service_registration_time"] is not None else None),
        "held_at_T": {str(k): str(k) in bounds and bounds[str(k)]["time"] + ev["tolerance"] <= ev["T"]
                      for k in range(1, len(witnesses) + 1)},
        "view_consistent": now["authentic"] and all(r.get("consistent_with_current", True) for r in out),
    }


def main(suite):
    vectors = json.loads((suite / "manifest.json").read_text(encoding="utf-8"))["vectors"]
    bad = 0
    for v in vectors:
        want = json.loads((suite / v["dir"] / "expected.json").read_text(encoding="utf-8"))
        want.pop("description")
        got = evaluate(suite / v["dir"])
        diff = [k for k in {**want, **got} if want.get(k) != got.get(k)]
        print(f"{v['id']:34} {'agrees' if not diff else 'DIFFERS in ' + ', '.join(diff)}")
        bad += bool(diff)
    print(f"{len(vectors) - bad} of {len(vectors)} vectors agree")
    return 1 if bad or not vectors else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent))
