# What a label says — and what it does not

> 🌐 **English** · [Русский](labels.ru.md) · [Español](labels.es.md) · [Français](labels.fr.md) · [中文](labels.zh.md)

Every label HISTOR issues is an [MTL/1](https://github.com/alexar76/aicom/blob/main/awr/adoption/mcp-trust-label/PROFILE.md)
label: a standalone AWR/2 `VerificationVerdict`, signed by the log's `did:key`, verifiable offline
with any AWR/2 verifier. HISTOR is, as far as we know, the first issuer of that profile against
real servers.

## The subject

Number-masked and whitespace-only review views do not replace the literal canonical MTL digest. Numeric edits are not automatically cosmetic: a per-call price can change without a schema change. Separate description, schema and membership counts, their overlapping flags and missing evidence: [measurement limits](measurement-limits.md).

A label is about the pair **(server identity, advertised tool set)** — not the code, not the
package, not the publisher. The subject is an MCP Server Descriptor:

```json
{
  "mtl": "1",
  "server": { "name": "io.example/weather", "registry": "urn:awr:mtl:1:registry:registry.modelcontextprotocol.io" },
  "toolSet": { "count": 2, "names": ["get_weather", "list_cities"], "digestSRI": "sha256-…" },
  "artifact": { "transport": "streamable-http", "endpoint": "https://example.com/mcp" }
}
```

The descriptor carries no time and, in HISTOR, no version: an unchanged server produces the same
subject digest every day, so detecting a change is comparing two digests. (A registry version bump
with identical tools must not read as "definitions changed".)

```mermaid
flowchart LR
    T["tools/list result<br/>(every page)"] --> N["normalise each tool<br/>name · description ·<br/>inputSchema · outputSchema?"]
    N --> O["sort by UTF-16 code units<br/>(not locale, not code points)"]
    O --> J["RFC 8785 canonical JSON"]
    J --> H["SHA-256 → tool-set digest"]
    H --> D["descriptor"]
    D --> J2["RFC 8785"] --> H2["SHA-256 → subject digest<br/>= verifiedWork.digestSRI"]
```

Numbers are read as IEEE 754 doubles and written the way RFC 8785 says, which is how
`JSON.stringify` writes them: `0.5`, `1e+21`, `5` for `5.0`. Until MTL/1.1 (31 October 2026) a set
with a fraction anywhere in its schemas got no digest (`MTL-NUM-001`), and so did an empty set and
one that repeats a name; on that day 5,159 servers HISTOR had read were in that state, 4,941 of them
for a fraction. Now only an entry with no name (`MTL-SUBJ-001`) or a number with no double
(`1e400`, `MTL-NUM-001`) leaves a set without a digest, and a set with integers only gets the same
bytes, and digest, as before. A set that gains its first digest is not counted as a change.
Since 22 November 2026 a schema nested deeper than 512 levels, counting the tools array as level 1
(`mcp-tool-set-digest/1` section 12), is a third such case (`MTL-SUBJ-005`); before that HISTOR
refused any answer nested deeper than 128 levels as a protocol error.

## The four methods

| Method | Issued | `pass` | `fail` | `inconclusive` |
|---|---|---|---|---|
| `tool-set-observation` | first time a target shows a tool set | tool set drained and digested | **never** | an entry with no name; a number with no double |
| `tool-def-pattern-scan` | with every new observation, and again when WARDEN's pattern set changes | no pattern matched | **never** | one or more matches, each listed with its tier |
| `tool-set-continuity` | each crawl (≥ 20 h apart) once a prior label exists | same subject digest as the prior label | the digests differ | no digest on one side; the current observation failed |
| `name-threat-match` | with every new observation | name and endpoint on no record | **never** | a record matched (a naming signal, not evidence about code) |

`fail` exists only for continuity, because it is a mechanical statement about two committed digests.
A pattern match cannot establish that a definition is wrong — the shipped pattern set flags a tool
that legitimately takes an `api_key` — so the honest non-`pass` outcome is `inconclusive`, and every
match carries its WARDEN tier: `block` rules can refuse a connection in WARDEN, `advise` rules never
do. Labels carry **no score**: the only number available would be a product of gate constants, and
publishing it as a 0–1 safety score would be the most misleading thing a label could do.

## How the desk renders them

MTL/1 §9.2 binds any registry that displays labels, and HISTOR's own desk and badges follow it.

| Outcome | Rendered as | Never as |
|---|---|---|
| observation `pass` | "Tool definitions pinned ‹date›" | Verified, Audited |
| continuity `pass` | "unchanged since ‹date›" | Stable and secure |
| continuity `fail` | "tool definitions changed ‹date›", amber, with the diff | Compromised, rug pull detected |
| scan `inconclusive` | "N patterns matched — read the definition", neutral | Failed, Dangerous, red |
| no label | "not observed" + the status | Failed, or ranked below an inconclusive |

## Verifying a label yourself

```bash
curl -sS https://histor.modelmarket.dev/api/v1/labels/<label-id> -o label.json
pip install awr                                 # the AWR/2 reference implementation
python -m awr verify label.json                 # "valid": true, "profile": null (a verdict is not a receipt)

# Recompute the subject digest from the evidence, as MTL/1 §4.6 asks a registry to:
curl -sS https://histor.modelmarket.dev/api/v1/descriptors/<subject-digest> -o msd.json
python -m awr digest msd.json                    # must equal credentialSubject.verifiedWork.digestSRI
```

The evidence a label cites is served by digest and never changes: `/api/v1/toolsets/<sri>`,
`/api/v1/descriptors/<sri>`, `/api/v1/pattern-sets/<sri>`, `/api/v1/record-sets/<sri>`. A consumer
should cache them by digest when it receives a label, so the label keeps its meaning even if HISTOR
disappears.

## Hints: the extras digest (since 5 December 2026)

The subject digest covers names, descriptions and schemas. Annotations such as `readOnlyHint`, titles and `_meta` are
outside it. Since profile revision 1.3 (5 December 2026) every observation and continuity label also names the set's
extras digest in `mcpTrustLabel.toolSet.extras` (profile `mcp-tool-set-digest/1#8.1`, or `"none": true` for a set
whose tools carry none), with the evidence `mcp-tool-extras`. A continuity label carries the prior label's as
`priorExtras`, and a hint that moves while the definitions hold gets its own continuity label at the read that saw it.
The verdict still covers the subject digest only. A label from before 1.3 names no extras digest, and its silence says
nothing about the hints.

The extras body is served by digest like the other evidence: `/api/v1/tool-extras/<sri>`. With the set
(`/api/v1/toolsets/<sri>`) it gives every tool's per-tool digests (`mcp-tool-set-digest/1` section 9), so a record that
names a tool by those two digests, such as an AMEP interpretation record or a gateway's log, can be checked against
exactly the set a label covers:

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  <label id> <tool> <contract hex> <extras hex>
```

A record that gives the time of a call rather than a label is checked against the label that speaks for that time.
`/api/v1/servers/<id>?at=<time>` returns, as `labelsAt`, the observation and continuity labels of HISTOR's latest read
at or before that time (`atOrBefore`) and of its first read after it (`after`), however far back the time lies. A read
says what the server served when it was made; between two reads the log says nothing, and only a label of revision
1.3 or later can settle a hint. The script takes the server's id and the time in place of the label, and prints the
gap between the read and the time:

```bash
python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \
  --server <server id> --at <RFC 3339 time> <tool> <contract hex> <extras hex>
```

The script, and a worked example with a tool whose `readOnlyHint` went false → true while its description says it
writes: [amep-worked-example-2026-12-04](https://github.com/alexar76/aicom/tree/main/artifacts/amep-worked-example-2026-12-04) (aicom monorepo).

## Whose view: servers read signed in (since 1 January 2027)

Some servers list their tools only after a login, and what they list can depend on the account, its plan and its
permissions. HISTOR reads about forty of them with accounts of its own, made for this and holding no data. Since
profile revision 1.4 a label over such a read says so inside the signature: `mcpTrustLabel.access`
(`signedIn`, `account`, `method`), and `scope` adds that the set is the one advertised to HISTOR's signed-in account and
that another account or plan may be shown more or fewer tools. A continuity label whose prior label was read with
other access carries the prior's as `priorAccess`, and its scope says a difference may be one of view. On a 1.4 label
the absence of `access` means the set was read without credentials; a label from before 1.4 says nothing either way.
The first signed-in reads of 1 January 2027 were labelled under 1.3, so each of those servers gets a continuity label
naming the account at its next read.

## Known limits, stated inside every label

Each label's `scope` sentence is inside the signature, so no page template can soften it:

- advertised text only — no source read, no package resolved, no tool invoked;
- a server can serve identical definitions and change behaviour;
- a server can show different clients different definitions; a single crawler cannot see that,
  which is why `/check` exists and why a second, separately operated observer is the next step;
- observation time is HISTOR's assertion; the log makes it impossible to change afterwards, not
  impossible to have lied about at the time;
- endpoints behind authentication answer 401 to HISTOR and are recorded as not observed.
