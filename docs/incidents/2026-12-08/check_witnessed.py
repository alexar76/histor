import hashlib
import json
import urllib.request

LOG = "https://logs.modelmarket.dev/log/v1/api/v1/log"
SIZE, ROOT = 4419348, "c009af3b01769517710fb97a4b1e5eb2de29c66b1e0ab71e0aac7fd7f5780cca"

def get(path):
    with urllib.request.urlopen(LOG + path, timeout=30) as r:
        return json.load(r)

def node(left, right):
    return hashlib.sha256(b"\x01" + left + right).digest()

def consistent(first, second, proof, first_root, second_root):  # RFC 9162, section 2.1.4.2
    path = list(proof)
    if first & (first - 1) == 0:
        path.insert(0, first_root)
    fn, sn = first - 1, second - 1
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
    return sn == 0 and fr == first_root and sr == second_root

head = get("/sth")
proof = get(f"/proof/consistency?first={SIZE}&second={head['treeSize']}")["proof"]
ok = consistent(SIZE, head["treeSize"], [bytes.fromhex(h) for h in proof],
                bytes.fromhex(ROOT), bytes.fromhex(head["rootHash"]))
print(head["treeSize"], head["timestamp"], "extends the witnessed checkpoint" if ok else "DOES NOT extend it")
