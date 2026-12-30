### Public transparency-log example for SUPP-06

HISTOR is a public log of observed MCP tool definitions. Use its read-only API to see what signed tree heads, inclusion proofs, consistency proofs and witnessed checkpoints look like before building the `<LAB_TLOG>` fixture for [SUPP-06](https://github.com/OWASP/MCP-Security-Testing-Guide/blob/main/03.%20MCP%20Threats%20and%20Attack%20Patterns/3.13-supply-chain.md). The lab fixture still supplies the publisher identity, test revisions and expected results.

The following example uses Bash, curl and jq. Both tree sizes belong to the same log origin, `logs.modelmarket.dev/log/v2`.

```bash
set -euo pipefail
base=https://histor.modelmarket.dev
first=119594
second=686575

get() { curl -fsS --max-time 20 "$base$1"; }

get "/api/v1/log/sth/$first" | jq '{treeSize, rootHash, timestamp}'
get "/api/v1/log/sth/$second" | jq '{treeSize, rootHash, timestamp}'
get "/api/v1/log/proof/consistency?first=$first&second=$second" |
  jq '{first, second, hashes: (.proof | length)}'
get "/api/v1/log/proof/inclusion?leaf_index=0&tree_size=$second" |
  jq '{leafIndex, treeSize, hashes: (.proof | length)}'
get "/api/v1/log/checkpoint/$second" | sed -n '1,3p'
```

The two heads should report tree sizes `119594` and `686575`. The consistency response should name those same sizes. The inclusion response should name leaf index `0` and tree size `686575`. Both proofs contain 20 hashes. The checkpoint starts with the log origin and size `686575`. The full response includes the witness cosignatures. These commands inspect the API responses. The log documentation explains how to verify proofs against trusted keys and roots. [HISTOR log documentation](https://github.com/alexar76/histor/blob/main/docs/log.md)

For a signed observation lookup, the following GET uses an already listed public package. The returned data can change as new observations are published.

```bash
curl -fsS --max-time 20 --get \
  --data-urlencode 'package=npm:mcp-google-ads' \
  https://histor.modelmarket.dev/api/v1/check |
  jq '{type, match, package: .query.package, signature: .signature.alg}'
```

Expect `histor.check/v1` and `match: no-digest`. This means the lookup supplied no client tool set to compare. For public examples, `POST /api/v1/check` with `tools` or `toolSetDigest` and `contribute: false` can request a signed comparison. [HISTOR API reference](https://github.com/alexar76/histor/blob/main/docs/api.md#check)

#### Scope

1. HISTOR signs its own observations from unauthenticated registry MCP endpoints and sandboxed packages. Verify the lab publisher's identity and signature separately.
2. Keep every lab revision and private manifest in the lab. The public tool-definition log accepts no third-party writes.
3. The maintainers' published Sigstore/Rekor revision examples cover their own registry entries. They illustrate a mechanism each publisher can adopt.
